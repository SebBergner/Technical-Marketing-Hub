"""Graph client and catalogue sync, exercised without credentials.

`httpx.MockTransport` plus an injected token provider means the whole path —
auth handling, throttling, paging, delta, the Sites.Selected diagnosis, sync
and write-back — is covered before IT delivers anything. When credentials do
arrive the remaining unknowns are the real column internal names, and nothing
else.

Payload shapes follow the Graph v1.0 reference for driveItem and listItem.
"""
from __future__ import annotations

import base64
import json

import httpx
import pytest

from backend.integrations.graph.client import (
    DeltaTokenExpired, GraphAuthError, GraphClient, GraphError, GraphPermissionError,
)
from backend.integrations.graph.sync import build_assets, sync_catalogue

SITE_URL = "https://ptccloud.sharepoint.com/sites/EXT-TDD"
SITE_ID = "ptccloud.sharepoint.com,guid-1,guid-2"
DRIVE_ID = "drive-abc"


def fake_token(roles=("Sites.Selected",)) -> str:
    """A JWT-shaped token carrying a roles claim.

    Shaped like the real thing because the client reads `roles` off it to tell
    "no permission consented" apart from "wrong site URL" — the two look
    identical from outside, and a shapeless token would skip that path.
    """
    def seg(obj):
        raw = base64.urlsafe_b64encode(json.dumps(obj).encode()).decode()
        return raw.rstrip("=")
    return f'{seg({"alg": "RS256"})}.{seg({"aud": "https://graph.microsoft.com", "roles": list(roles)})}.sig'


def client_for(handler, roles=("Sites.Selected",)) -> GraphClient:
    return GraphClient(
        tenant_id="t", client_id="c", client_secret="s", site_url=SITE_URL,
        transport=httpx.MockTransport(handler),
        token_provider=lambda: fake_token(roles),
    )


def folder(name, demo_type="Live Demo Kit", item_id=None, path="", **fields):
    payload = {
        "id": item_id or f"id-{name}",
        "name": name,
        "folder": {"childCount": 3},
        "webUrl": f"{SITE_URL}/Demo%20Catalog/{name}",
        "lastModifiedDateTime": "2025-07-21T10:00:00Z",
        "parentReference": {"path": f"/drives/{DRIVE_ID}/root:{path}"},
    }
    columns = {"Segment": "CAD", "Language": "English",
               "Product": "30;#Creo Parametric", **fields}
    if demo_type:
        columns["DemoType"] = demo_type
    payload["listItem"] = {"fields": columns}
    return payload


def file_item(name, path):
    return {
        "id": f"file-{name}",
        "name": name,
        "file": {"mimeType": "video/mp4"},
        "parentReference": {"path": f"/drives/{DRIVE_ID}/root:{path}"},
    }


# ─────────────────────────────────────────────────────────────────── auth
def test_bearer_token_is_attached():
    seen = {}

    def handler(request):
        seen["auth"] = request.headers.get("authorization")
        return httpx.Response(200, json={"id": SITE_ID, "displayName": "TDD"})

    client_for(handler).resolve_site()
    assert seen["auth"] == f"Bearer {fake_token()}"


def test_401_is_reported_as_an_auth_problem():
    with pytest.raises(GraphAuthError):
        client_for(lambda r: httpx.Response(401, json={})).resolve_site()


# ──────────────────────── the Sites.Selected two-step trap (the big one)
def test_403_says_the_site_grant_is_probably_missing():
    """A valid token plus 403 on everything is the signature of step 2 being
    skipped. The error must say so, or a day gets lost debugging our code."""
    with pytest.raises(GraphPermissionError) as exc:
        client_for(lambda r: httpx.Response(403, json={})).resolve_site()

    message = str(exc.value)
    assert "Sites.Selected" in message
    assert "sites/{siteId}/permissions" in message


def test_verify_access_separates_bad_credentials_from_missing_grant():
    def bad_token():
        raise GraphAuthError("invalid_client: secret expired")

    client = GraphClient(tenant_id="t", client_id="c", client_secret="s",
                         site_url=SITE_URL,
                         transport=httpx.MockTransport(lambda r: httpx.Response(200, json={})),
                         token_provider=bad_token)
    result = client.verify_access()
    assert result["token"]["ok"] is False
    assert "tenant id" in result["diagnosis"]
    assert "site" not in result, "must not continue past a token failure"


def test_verify_access_names_the_missing_consent_when_the_token_has_no_roles():
    """Measured on the real tenant 2026-08-26: IT created the app and issued a
    secret, but never added the Sites.Selected permission. The token is valid
    and every call 401s, which reads as a bad secret. Only the empty roles
    claim says otherwise, so the check must not blame the site URL."""
    result = client_for(lambda r: httpx.Response(401, json={}), roles=()).verify_access()

    assert result["token"]["ok"] is True
    assert result["granted_permissions"] == []
    assert "NO application permissions" in result["diagnosis"]
    assert "Grant admin consent" in result["diagnosis"]
    assert result["site"]["error"] == "not attempted",         "no point calling the site — it cannot succeed"


def test_verify_access_spots_a_permission_granted_on_the_wrong_api(monkeypatch):
    """The real failure on 2026-08-26, and the nastiest of the three.

    Azure lists TWO APIs that each expose a permission named 'Sites.Selected'
    -- Microsoft Graph and the legacy SharePoint API. IT picked the SharePoint
    one. The portal then shows a green "Granted for PTC", so it looks finished,
    while every Graph call still 401s with an empty roles claim.

    Reporting that as "no permission consented" would send IT to add a
    permission they can plainly see is already there.
    """
    client = client_for(lambda r: httpx.Response(401, json={}), roles=())
    monkeypatch.setattr(client, "roles_on_legacy_sharepoint",
                        lambda: ["Sites.Selected"])

    result = client.verify_access()

    assert result["granted_permissions"] == []
    assert result["legacy_sharepoint_permissions"] == ["Sites.Selected"]
    assert "WRONG API" in result["diagnosis"]
    assert "Microsoft Graph" in result["diagnosis"]


def test_the_legacy_api_probe_never_raises():
    """It is a hint, not a gate -- it must not be able to break verify_access."""
    def explode():
        raise GraphAuthError("nope")

    client = GraphClient("t", "c", "s", site_url=SITE_URL, token_provider=explode)
    assert client.roles_on_legacy_sharepoint() == []

    no_site = GraphClient("t", "c", "s", token_provider=lambda: fake_token())
    assert no_site.roles_on_legacy_sharepoint() == []


def test_granted_roles_survives_a_token_it_cannot_parse():
    """Never let introspection break a run; an unreadable token just reports
    nothing rather than raising."""
    client = GraphClient("t", "c", "s", token_provider=lambda: "not-a-jwt")
    assert client.granted_roles() == []


def test_verify_access_diagnoses_a_forbidden_site():
    result = client_for(lambda r: httpx.Response(403, json={})).verify_access()
    assert result["token"]["ok"] is True
    assert result["site"]["ok"] is False
    assert "step 2" in result["diagnosis"]


def test_verify_access_reports_read_only_when_write_is_absent():
    def handler(request):
        if request.url.path.endswith("/permissions"):
            return httpx.Response(200, json={"value": [{"roles": ["read"]}]})
        return httpx.Response(200, json={"id": SITE_ID, "displayName": "TDD",
                                         "webUrl": SITE_URL})

    result = client_for(handler).verify_access()
    assert result["permissions"]["roles"] == ["read"]
    assert "write-back will not" in result["diagnosis"]


def test_verify_access_confirms_a_full_grant():
    def handler(request):
        if request.url.path.endswith("/permissions"):
            return httpx.Response(200, json={"value": [{"roles": ["write"]}]})
        return httpx.Response(200, json={"id": SITE_ID, "webUrl": SITE_URL})

    assert "Fully configured" in client_for(handler).verify_access()["diagnosis"]


# ────────────────────────────────────────────────────────────── resolution
def test_site_url_is_parsed_into_a_graph_lookup():
    seen = {}

    def handler(request):
        seen["path"] = request.url.path
        return httpx.Response(200, json={"id": SITE_ID, "displayName": "TDD"})

    site = client_for(handler).resolve_site()
    assert seen["path"] == "/v1.0/sites/ptccloud.sharepoint.com:/sites/EXT-TDD"
    assert site.site_id == SITE_ID


def test_find_drive_matches_by_name_case_insensitively():
    def handler(request):
        return httpx.Response(200, json={"value": [
            {"id": "d1", "name": "Documents"},
            {"id": DRIVE_ID, "name": "Demo Catalog"}]})

    client = client_for(handler)
    assert client.find_drive(SITE_ID, "demo catalog").drive_id == DRIVE_ID
    assert client.find_drive(SITE_ID, "Nope") is None


# ─────────────────────────────────────────────────────── paging & throttling
def test_next_link_is_followed():
    pages = [
        {"value": [{"id": "1"}], "@odata.nextLink": f"{'https://graph.microsoft.com/v1.0'}/page2"},
        {"value": [{"id": "2"}]},
    ]
    calls = []

    def handler(request):
        calls.append(str(request.url))
        return httpx.Response(200, json=pages[len(calls) - 1])

    drives = client_for(handler).list_drives(SITE_ID)
    assert len(calls) == 2 and len(drives) == 2


def test_429_is_retried_honouring_retry_after(monkeypatch):
    monkeypatch.setattr("backend.integrations.http_policy.time.sleep", lambda _: None)
    calls = []

    def handler(request):
        calls.append(1)
        if len(calls) < 3:
            return httpx.Response(429, headers={"Retry-After": "1"}, json={})
        return httpx.Response(200, json={"id": SITE_ID})

    assert client_for(handler).resolve_site().site_id == SITE_ID
    assert len(calls) == 3


def test_403_is_never_retried(monkeypatch):
    """A permission failure is a state, not a transient fault."""
    monkeypatch.setattr("backend.integrations.http_policy.time.sleep", lambda _: None)
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(403, json={})

    with pytest.raises(GraphPermissionError):
        client_for(handler).resolve_site()
    assert len(calls) == 1


# ──────────────────────────────────────────────────────────────────── delta
def test_delta_collects_pages_and_returns_the_token():
    pages = [
        {"value": [{"id": "a"}],
         "@odata.nextLink": "https://graph.microsoft.com/v1.0/next"},
        {"value": [{"id": "b"}],
         "@odata.deltaLink": "https://graph.microsoft.com/v1.0/d?token=NEXT123"},
    ]
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(200, json=pages[len(calls) - 1])

    page = client_for(handler).delta(DRIVE_ID)
    assert [i["id"] for i in page.items] == ["a", "b"]
    assert page.delta_token == "NEXT123"


def test_expired_delta_token_raises_so_the_caller_resyncs():
    """410 Gone is normal. Swallowing it makes sync silently stop working."""
    with pytest.raises(DeltaTokenExpired):
        client_for(lambda r: httpx.Response(410, json={})).delta(DRIVE_ID, token="old")


# ──────────────────────────────────────────────────────────────── write-back
def test_update_fields_sends_if_match():
    seen = {}

    def handler(request):
        seen["method"] = request.method
        seen["if_match"] = request.headers.get("if-match")
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"ConsensusUUID": "uuid-1"})

    client_for(handler).update_fields(
        SITE_ID, "list-1", "item-1", {"ConsensusUUID": "uuid-1"}, etag="etag-9")

    assert seen["method"] == "PATCH"
    assert seen["if_match"] == "etag-9"
    assert seen["body"] == {"ConsensusUUID": "uuid-1"}


def test_412_explains_the_concurrent_edit():
    """SharePoint's own UI is a second writer; a stale overwrite must fail loudly."""
    with pytest.raises(GraphError, match="changed in SharePoint"):
        client_for(lambda r: httpx.Response(412, json={})).update_fields(
            SITE_ID, "l", "i", {"x": 1}, etag="stale")


def test_download_url_is_extracted():
    def handler(request):
        return httpx.Response(200, json={
            "id": "v1", "@microsoft.graph.downloadUrl": "https://cdn/tmp/video.mp4"})

    assert client_for(handler).download_url(DRIVE_ID, "v1") == "https://cdn/tmp/video.mp4"


# ────────────────────────────────────── sync mapping (the structural rule)
def test_only_top_level_folders_with_a_demo_type_become_assets():
    items = [
        folder("AAX LDK v.1"),
        folder("Nested Thing", path="/AAX LDK v.1"),        # depth > 0
        folder("No Type Here", demo_type=None),             # missing Demo Type
    ]
    assets, result = build_assets(items)

    assert [a.title for a in assets] == ["AAX LDK v.1"]
    assert result.skipped_no_demo_type == 1


def test_files_are_attributed_to_their_top_level_folder():
    items = [
        folder("AAX LDK v.1"),
        file_item("AAX Demo Video.mp4", "/AAX LDK v.1"),
        file_item("guide.docx", "/AAX LDK v.1/Documentation"),
        file_item("part.prt.1", "/AAX LDK v.1/Dataset/Models"),
    ]
    assets, result = build_assets(items)
    asset = assets[0]

    assert result.resources == 3
    assert asset.resource_count == 3
    assert asset.video_count == 1
    # CAD counted but not listed — 42% of the real catalogue is version files.
    assert asset.resource_counts["cad"] == 1
    assert not [r for r in asset.resources if r.kind.value == "cad"]
    assert asset.main_video == "AAX Demo Video.mp4"


def test_only_cad_is_unlisted_and_markdown_is_a_document():
    """The `-xdp` Live Demo Kits (2026-12-18) carry their script as a `.md`.
    It was hidden as an unknown kind, under a note calling it CAD parts."""
    items = [
        folder("Navigate Overview-xdp"),
        file_item("Demo script.md", "/Navigate Overview-xdp"),
        file_item("settings.cfg", "/Navigate Overview-xdp"),
        file_item("part.prt.3", "/Navigate Overview-xdp/Models"),
    ]
    asset = build_assets(items)[0][0]

    kinds = {r.name: r.kind.value for r in asset.resources}
    assert kinds == {"Demo script.md": "document", "settings.cfg": "other"}
    assert asset.resource_count == 3
    assert asset.resource_counts == {"document": 1, "other": 1, "cad": 1}


def test_files_under_a_folder_with_no_demo_type_are_orphans():
    """295 top-level folders lack a Demo Type; their files must not be
    silently attached to some other asset."""
    items = [folder("Real Asset"), file_item("stray.mp4", "/Creo+ 12.0 PM Videos")]
    _, result = build_assets(items)
    assert result.orphan_files == 1
    assert result.resources == 0


def test_the_sync_names_what_the_hub_skips_for_content_health():
    """Content health (2026-11-11) lists the skipped folders and loose root
    files by name; _Archive is the library's own and not listed."""
    items = [folder("Real Asset"), folder("No Type Here", demo_type=None),
             folder("_Archive", demo_type=None),
             file_item("stray.mp4", "/No Type Here"), file_item("two.mp4", "/No Type Here"),
             file_item("Aircraft bulkhead.rar", "")]
    _, result = build_assets(items)
    assert [(f["name"], f["files"]) for f in result.skipped_folders] == [("No Type Here", 2)]
    assert result.skipped_folders[0]["web_url"].endswith("/No Type Here")
    assert [f["name"] for f in result.loose_files] == ["Aircraft bulkhead.rar"]


def test_cad_model_folders_become_cad_model_assets():
    """A folder with no Demo Type but ContentType 'CAD Model' is a standalone
    CAD dataset, not a demo -- measured 2026-09-09, 280 of them in the real
    catalogue, previously all falling into skipped_no_demo_type."""
    items = [
        folder("Adirondack Chair", demo_type=None, ContentType="CAD Model",
               CAD_x0020_Product="ProENGINEER Wildfire",
               Description="Complete assembly and drawings for a wooden chair."),
    ]
    assets, result = build_assets(items)

    assert len(assets) == 1
    asset = assets[0]
    assert asset.type.value == "cad_model"
    assert asset.title == "Adirondack Chair"
    assert asset.products == ["ProENGINEER Wildfire"]
    assert asset.description == "Complete assembly and drawings for a wooden chair."
    assert result.skipped_no_demo_type == 0


def test_cad_model_thumbnail_is_made_absolute(monkeypatch):
    """`Image` is a site-relative path on the live tenant (measured
    2026-09-09), never a full URL -- an <img src> built from it would
    otherwise resolve against our own origin and 404 every time."""
    from backend.config import settings
    monkeypatch.setattr(settings, "graph_site_url",
                        "https://ptccloud.sharepoint.com/sites/EXT-TDD")

    items = [folder("Adirondack Chair", demo_type=None, ContentType="CAD Model",
                    Image="/sites/EXT-TDD/SiteAssets/CAD Model/Adirondack Chair.png")]
    asset = build_assets(items)[0][0]

    assert asset.thumbnail_url == (
        "https://ptccloud.sharepoint.com/sites/EXT-TDD/SiteAssets/CAD Model/"
        "Adirondack Chair.png")


def test_a_folder_with_neither_demo_type_nor_cad_model_is_still_skipped():
    items = [folder("Mystery Folder", demo_type=None, ContentType="Folder")]
    assets, result = build_assets(items)

    assert assets == []
    assert result.skipped_no_demo_type == 1


def test_cad_model_files_are_attributed_as_resources():
    items = [
        folder("Adirondack Chair", demo_type=None, ContentType="CAD Model"),
        file_item("Adirondack Chair.zip", "/Adirondack Chair"),
    ]
    assets, result = build_assets(items)
    asset = assets[0]

    assert result.resources == 1
    assert asset.resource_count == 1


def test_columns_map_through_shared_logic():
    items = [folder("Kit v.1", Product="30;#Creo Parametric;#42;#Windchill PDMLink",
                    Segment="IoT,PLM", Language="Chinese (People's Republic of China)")]
    asset = build_assets(items)[0][0]

    assert asset.products == ["Creo Parametric", "Windchill PDMLink"]
    assert asset.segment == "IoT"
    assert asset.segments == ["IoT", "PLM"]  # every segment, the first as `segment`
    assert asset.language == "zh"


def test_customer_facing_comes_from_the_video_filenames():
    items = [
        folder("Kit A"),
        file_item("Kit A Demo - Internal Only.mp4", "/Kit A"),
        folder("Kit B", item_id="id-KitB"),
        file_item("Kit B Demo - Customer Facing.mp4", "/Kit B"),
    ]
    by_title = {a.title: a for a in build_assets(items)[0]}
    assert by_title["Kit A"].customer_facing is False
    assert by_title["Kit B"].customer_facing is True


# ─────────────────────── Brightcove Gallery migration (HLR-A8, A9, B5)
def test_a_video_demo_type_becomes_a_video_asset():
    """The Demo Type the Gallery migration writes. Same AssetType as a
    Consensus video, so the one Type filter covers both."""
    asset = build_assets([folder("Polaris AR", demo_type="Video")])[0][0]
    assert asset.type.value == "video"


def test_single_valued_managed_metadata_is_unwrapped():
    """Measured on the test library 2026-09-28: a single-valued managed
    metadata column is one dict, not a list. It used to be stored as the
    string "{'Label': ...}"."""
    term = {"Label": "Creo Parametric", "TermGuid": "0f90d5b6", "WssId": 183}
    asset = build_assets([folder("Kit v.1", Product=term)])[0][0]
    assert asset.products == ["Creo Parametric"]


def test_the_customer_facing_column_overrules_the_filename():
    """An explicit column is a statement; the filename rule is a guess that
    defaults to customer-facing, which would expose GXC internal videos."""
    items = [
        folder("Internal Clip", demo_type="Video", Customer_x0020_Facing=False),
        file_item("Internal Clip - Customer Facing.mp4", "/Internal Clip"),
        folder("Plain Clip", demo_type="Video", item_id="id-plain", Customer_x0020_Facing=False),
        file_item("Plain Clip.mp4", "/Plain Clip"),
    ]
    by_title = {a.title: a for a in build_assets(items)[0]}
    assert by_title["Internal Clip"].customer_facing is False
    assert by_title["Plain Clip"].customer_facing is False


def test_unset_yes_no_columns_leave_the_filename_rule_alone():
    """Both columns are empty on every demo asset today (2026-09-28), so the
    live catalogue must come out exactly as before."""
    items = [folder("Kit A"), file_item("Kit A Demo - Internal Only.mp4", "/Kit A")]
    asset = build_assets(items)[0][0]
    assert asset.customer_facing is False
    assert asset.has_narrated_audio is None


def test_contains_audio_column_is_read():
    asset = build_assets([folder("Clip", demo_type="Video", Contains_x0020_Audio=True)])[0][0]
    assert asset.has_narrated_audio is True


def test_the_stale_twin_yes_no_columns_are_not_read():
    """`…0` are the site-column copies, not the library's own, as with
    Demo_x0020_Type0."""
    asset = build_assets([folder("Clip", demo_type="Video",
                                 Customer_x0020_Facing0=False)])[0][0]
    assert asset.customer_facing is True


def test_original_publish_date_is_preferred_over_last_modified():
    asset = build_assets([folder("Clip", demo_type="Video",
                                 OriginalPublishDate="2019-05-14T00:00:00Z")])[0][0]
    assert str(asset.uploaded_at) == "2019-05-14"


def test_without_a_publish_date_or_files_the_folder_date_is_kept():
    asset = build_assets([folder("Kit v.1")])[0][0]
    assert str(asset.uploaded_at) == "2025-07-21"


def dated_file(name, path, modified):
    return {**file_item(name, path), "lastModifiedDateTime": f"{modified}T09:00:00Z"}


def test_without_a_publish_date_a_kit_is_as_old_as_its_main_video():
    """2026-10-14: 545 of 745 kit folders carry the day the library was
    moved (2024), while their files kept their own dates."""
    asset = build_assets([folder("Kit v.1"),
                          dated_file("Kit Demo Video.mp4", "/Kit v.1", "2019-03-02"),
                          dated_file("Kit Script.docx", "/Kit v.1", "2023-06-01")])[0][0]
    assert asset.main_video == "Kit Demo Video.mp4"
    assert str(asset.uploaded_at) == "2019-03-02", "the video, not the newer script"


def test_a_kit_without_video_takes_its_newest_file():
    asset = build_assets([folder("Kit v.1"),
                          dated_file("Script.docx", "/Kit v.1", "2018-01-05"),
                          dated_file("Slides.pptx", "/Kit v.1", "2020-11-30")])[0][0]
    assert str(asset.uploaded_at) == "2020-11-30"


def test_a_stated_publish_date_still_wins_over_the_files():
    asset = build_assets([folder("Kit v.1", OriginalPublishDate="2024-09-01T00:00:00Z"),
                          dated_file("Kit Demo Video.mp4", "/Kit v.1", "2019-03-02")])[0][0]
    assert str(asset.uploaded_at) == "2024-09-01"
    assert asset.date_stated is True, "the tile says Published"


def test_a_date_read_off_the_files_is_not_a_stated_one():
    """Serge, 2026-10-23: show the publication date, not a copy date."""
    asset = build_assets([folder("Kit v.1"),
                          dated_file("Kit Demo Video.mp4", "/Kit v.1", "2018-12-13")])[0][0]
    assert str(asset.uploaded_at) == "2018-12-13"
    assert asset.date_stated is False, "the tile says Updated"


def test_deleted_items_are_ignored():
    items = [folder("Gone"), {"id": "x", "name": "Gone", "folder": {},
                              "deleted": {"state": "deleted"},
                              "parentReference": {"path": f"/drives/{DRIVE_ID}/root:"}}]
    assets, _ = build_assets(items)
    assert len(assets) == 1


# ─────────────────────────── "nothing changed" vs "nothing found"
def test_an_unchanged_delta_says_so_rather_than_reporting_zeros():
    """Reported by Liwei from the live tenant: a second SharePoint sync showed
    assets 0, resources 0, orphan_files 0 — which reads as a broken run. It was
    the opposite: delta found nothing to do and the index was already correct.

    A row of zeros cannot distinguish "no work needed" from "enumerated the
    library and found no assets", and those are opposite situations.
    """
    class Repo:
        stamped = []
        def replace_source_rows(self, assets, source_system):
            raise AssertionError("an unchanged delta must not rewrite the mirror")
        def record_sync(self, source): self.stamped.append(source)
        def record_read(self, source, at): self.read.append((source, at))
        read = []

    def handler(request):
        path = request.url.path
        if ":/sites/" in path:
            return httpx.Response(200, json={"id": SITE_ID, "webUrl": SITE_URL})
        if path.endswith("/drives"):
            return httpx.Response(200, json={
                "value": [{"id": DRIVE_ID, "name": "Demo Catalog"}]})
        # A delta with a token and no items: nothing has changed upstream.
        return httpx.Response(200, json={
            "value": [], "@odata.deltaLink": "https://x/delta?token=fresh"})

    repo = Repo()
    result = sync_catalogue(client_for(handler), repo,
                            drive_name="Demo Catalog", delta_token="previous")

    assert result.unchanged is True
    assert result.as_dict()["unchanged"] is True
    assert result.assets == 0, "no work was done, and that is the point"
    assert result.delta_token == "fresh", "the cursor still moves forward"
    assert repo.stamped == ["sharepoint"], \
        "we did check upstream, so freshness must advance even with no changes"
    # ... and as of when it read (D16): what an edit is compared with.
    assert [src for src, _ in repo.read] == ["sharepoint"] and repo.read[0][1][:2] == "20"


def test_a_real_sync_is_not_marked_unchanged():
    assets, result = build_assets([folder("A Kit")])
    assert result.unchanged is False
    assert result.assets == 1


def test_an_unchanged_run_still_reports_the_standing_total():
    """`indexed` promises "how many are in the index now", so an unchanged run
    must read it from the index. Reporting the zero work it did made the
    catalogue look empty — the very confusion the unified report removes."""
    class Repo:
        def count_source_rows(self, source): return 455
        def record_sync(self, source, fingerprint=None): pass
        def replace_source_rows(self, assets, source_system):
            raise AssertionError("an unchanged delta must not rewrite the mirror")

    def handler(request):
        path = request.url.path
        if ":/sites/" in path:
            return httpx.Response(200, json={"id": SITE_ID, "webUrl": SITE_URL})
        if path.endswith("/drives"):
            return httpx.Response(200, json={
                "value": [{"id": DRIVE_ID, "name": "Demo Catalog"}]})
        return httpx.Response(200, json={
            "value": [], "@odata.deltaLink": "https://x/delta?token=fresh"})

    body = sync_catalogue(client_for(handler), Repo(), drive_name="Demo Catalog",
                          delta_token="previous").as_dict()

    assert body["unchanged"] is True
    assert body["indexed"] == 455, "a total, read from the index"
    assert body["examined"] == 0, "nothing was examined, and that is honest"


def test_a_delta_with_changes_re_enumerates_instead_of_replacing_with_the_page():
    """The bug, and the only test that would have caught it.

    The docstring on sync_catalogue has always said "any change triggers a full
    enumeration", because a partial page cannot rebuild folder membership — a
    file may move between assets and the page would not contain the folders
    needed to attribute it. The code did not do that. It kept the delta page
    and handed those few items to replace_source_rows, which replaces the
    mirror wholesale.

    On the live tenant, 2026-09-02: a delta returned 316 changed items and 455
    SharePoint assets became 308. Reported as a successful sync.

    So: a delta that finds changes must ask for everything, and the request it
    makes must carry no token.
    """
    calls = []

    def handler(request):
        path = request.url.path
        if ":/sites/" in path:
            return httpx.Response(200, json={"id": SITE_ID, "webUrl": SITE_URL})
        if path.endswith("/drives"):
            return httpx.Response(200, json={
                "value": [{"id": DRIVE_ID, "name": "Demo Catalog"}]})
        if "delta" in path:
            calls.append(str(request.url))
            if len(calls) == 1:
                # The delta: two items changed, and nothing else.
                return httpx.Response(200, json={
                    "value": [folder("Changed Kit")],
                    "@odata.deltaLink": "https://x/delta?token=fresh"})
            # The re-enumeration: everything.
            return httpx.Response(200, json={
                "value": [folder("Changed Kit"), folder("Untouched Kit"),
                          folder("Also Untouched")],
                "@odata.deltaLink": "https://x/delta?token=fresh"})
        return httpx.Response(200, json={"value": []})

    class Repo:
        written = None
        def replace_source_rows(self, assets, source_system, allow_shrink=False):
            if source_system == "seed":
                return 0
            self.written = [a.title for a in assets]
            return len(assets)
        def record_sync(self, source, fingerprint=None): pass
        def count_source_rows(self, source): return 0

    repo = Repo()
    result = sync_catalogue(client_for(handler), repo, drive_name="Demo Catalog",
                            delta_token="previous")

    assert len(calls) == 2, "a delta that found changes must ask again for everything"
    assert "token=previous" in calls[0], "the first call is the delta"
    assert "token" not in calls[1], "the second must be unconditional"
    assert result.full_resync is True

    assert repo.written is not None
    assert len(repo.written) == 3, \
        f"the mirror was written from the delta page, not the full library: {repo.written}"
    assert "Untouched Kit" in repo.written, \
        "an asset that did not change must survive the sync"


def test_a_mirror_built_by_an_older_mapping_is_rebuilt_once(tmp_path, monkeypatch):
    """Delta says "unchanged" when nothing moved in SharePoint, which would
    leave rows built the old way (kit dates, 2026-10-14) in place for good."""
    import backend.routers.graph as graph_router
    from backend.integrations.graph.sync import MAPPING_VERSION, SyncResult
    from backend.repositories.json_repo import JsonAssetRepository

    repo = JsonAssetRepository(str(tmp_path))
    repo.set_sync_token("sharepoint", "token-from-before")
    seen = []

    def fake_sync(client, repo, delta_token=None):
        seen.append(delta_token)
        return SyncResult(delta_token="next-token")

    monkeypatch.setattr(graph_router, "sync_catalogue", fake_sync)
    for part in ("_sync_vm_pages", "_sync_demo_video", "_sync_demo_pages",
                 "_sync_partner_access"):
        monkeypatch.setattr(graph_router, part, lambda client, repo: {"ok": True})

    graph_router.run_sync(object(), repo, "test")
    graph_router.run_sync(object(), repo, "test")
    assert seen == [None, "next-token"], "full once, then delta again"
    assert repo.sync_state("sharepoint")["mapping_version"] == MAPPING_VERSION


def test_a_kits_creator_is_who_created_its_main_video():
    """Liwei, 2026-10-14: the SharePoint file creator is the demo's owner."""
    def made(name, by):
        return {**file_item(name, "/Kit v.1"), "createdBy": {"user": {"displayName": by}}}
    asset = build_assets([folder("Kit v.1"), made("Kit Demo Video.mp4", "Hughes, Paul"),
                          made("Script.docx", "Wall, Eric"), made("Slides.pptx", "Wall, Eric")])[0][0]
    assert asset.creator == "Hughes, Paul"
    migrated = build_assets([folder("Kit v.1"), made("Kit.mp4", "SharePoint App")])[0][0]
    assert migrated.creator is None, "the migration's app account is nobody's creator"


def test_the_creator_survives_into_the_mirror(tmp_path):
    from backend.repositories.json_repo import JsonAssetRepository
    repo = JsonAssetRepository(str(tmp_path))
    made = {**file_item("Kit Demo Video.mp4", "/Kit v.1"),
            "createdBy": {"user": {"displayName": "Hughes, Paul"}}}
    assets, _ = build_assets([folder("Kit v.1"), made])
    repo.replace_source_rows(assets, source_system="sharepoint")
    assert repo.get(assets[0].id).creator == "Hughes, Paul"



def test_a_video_ticked_previewvideo_is_the_main_video_whatever_the_names_say():
    """2026-10-15: PreviewVideo is a person's choice; it beats the name rules.
    Two ticked: the more recently changed one."""
    from backend.services import sharepoint_mapping as m
    videos = [{"name": "Overview_CF.mp4", "audience": "customer_facing"},
              {"name": "Walkthrough.mp4", "audience": "unknown", "preview": True}]
    assert m.pick_main_video(videos) == "Walkthrough.mp4"
    videos[0].update(preview=True, modified_at="2026-10-15")
    videos[1]["modified_at"] = "2026-01-01"
    assert m.pick_main_video(videos) == "Overview_CF.mp4"
    assert m.pick_main_video([{"name": "A.mp4", "audience": "unknown"},
                              {"name": "B.mp4", "audience": "unknown"}]) is None


def test_submitted_by_is_read_from_the_folder():
    """submitted_by (2026-10-21): who submitted a demo made through the Hub.
    Read back as an address; the catalogue credits it as the creator."""
    items = [folder("Hub Kit", submitted_by="Jane.Doe@ptc.com"), folder("Old Kit")]
    by_title = {a.title: a for a in build_assets(items)[0]}
    assert by_title["Hub Kit"].submitted_by == "jane.doe@ptc.com"
    assert by_title["Old Kit"].submitted_by is None



def test_values_the_hub_infers_are_marked_assumed():
    """2026-10-28: Customer facing and Narrated audio from the file names,
    Language as English, unless the folder's columns say."""
    inferred = build_assets([folder("Kit v.1", Language="")])[0][0]
    assert set(inferred.assumed) >= {"customer_facing", "language"}
    stated = build_assets([folder("Kit v.1", Customer_x0020_Facing=False, Language="English")])[0][0]
    assert "customer_facing" not in stated.assumed and "language" not in stated.assumed
    assert stated.customer_facing is False


def test_an_empty_folder_is_dated_by_its_creation_not_its_last_edit():
    """2026-11-10: the CAD Product edit made the empty "Aircraft Bulkhead"
    read as published that day and top Recently published. A folder's last
    modification is any column edit; its creation is when it arrived."""
    edited = {"createdDateTime": "2024-03-25T08:00:00Z",
              "lastModifiedDateTime": "2026-11-10T15:00:00Z"}
    items = [{**folder("Aircraft Bulkhead", demo_type=None, ContentType="CAD Model"), **edited},
             {**folder("Empty Kit"), **edited}]
    assets, _ = build_assets(items)
    assert {a.title: str(a.uploaded_at) for a in assets} == {
        "Aircraft Bulkhead": "2024-03-25", "Empty Kit": "2024-03-25"}


def test_a_folder_without_a_creation_date_falls_back_to_its_last_edit():
    assets, _ = build_assets([folder("Old Kit")])
    assert str(assets[0].uploaded_at) == "2025-07-21"
