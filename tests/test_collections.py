"""Advanced Video Demos and Consensus links (Liwei / Elio, 2026-11-29)."""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from backend import access
from backend.auth import AuthMode
from backend.config import settings
from backend.integrations.graph import upload_writer as uw
from backend.services import consensus_link as cl
from backend.services import upload_targets as ut
from tests.test_auth import easyauth_headers

EDITOR = easyauth_headers("editor@ptc.com")
ANN = easyauth_headers("ann@ptc.com")
#: Maintain content only: links a video to Consensus, not lists.
METADATA = easyauth_headers("meta@ptc.com")
#: Manage Advanced Video Demos only: lists, and Admin at that tab alone.
CURATOR = easyauth_headers("curator@ptc.com")
PLAYLIST_UUID = "70dc179a-dd6e-4f80-8b25-0fd211eca9e3"
STREAMS_UUID = "b3c6d8a0-9a86-4e8c-a529-17b5021e2663"


def video(vid, title, folder, products, seconds, **extra):
    return {"id": vid, "type": "video", "title": title, "source": "sharepoint",
            "source_item_id": folder, "products": products, "segment": "ALM",
            "duration_seconds": seconds, "main_video": f"{title}.mp4",
            "thumbnail_url": f"https://sp/{vid}.jpg",
            "resources": [{"name": f"{title}.mp4", "kind": "video", "item_id": f"file-{vid}"}],
            **extra}


class FakeClient:
    def __init__(self):
        self.writes = []

    def get_list_item(self, drive_id, item_id):
        return {"@odata.etag": '"7"', "fields": {}}

    def update_list_item_fields(self, drive_id, item_id, fields, etag=None):
        self.writes.append((item_id, fields, etag))
        return fields


@pytest.fixture
def fake(monkeypatch):
    client = FakeClient()
    import backend.routers.uploads as up
    monkeypatch.setattr(up, "_client", lambda: client)
    client.has_column = True

    def target(c, key, fresh=False):
        return uw.Target(spec=ut.TARGETS[key], site_id="s", drive_id="d", list_id="l",
                         demo_content_type_id="0x0120", product_note_field=None,
                         choices={}, terms=None, has_consensus_uuid=client.has_column)
    monkeypatch.setattr(up, "_target", target)
    client.syncs = []
    monkeypatch.setattr(up, "_sync_soon", lambda repo, actor: client.syncs.append(actor))
    return client


@pytest.fixture
def client(tmp_path, monkeypatch, fake):
    from app import app
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    monkeypatch.setattr(settings, "auth_mode", AuthMode.EASYAUTH.value)
    monkeypatch.setattr(settings, "admin_username", "")
    monkeypatch.setattr(settings, "admin_password", "")
    (tmp_path / "mirror").mkdir()
    (tmp_path / "mirror" / "demo_video.json").write_text(json.dumps([
        video("video-ai", "Codebeamer AI Overview", "f-ai", ["Codebeamer"], 360),
        video("video-streams", "Codebeamer Streams", "f-streams", ["Codebeamer"], 291),
        video("video-ipe", "Windchill Integrated Product Engineering", "f-ipe",
              ["Windchill", "Codebeamer"], 172, segment="PLM"),
    ]), encoding="utf-8")
    (tmp_path / "mirror" / "sharepoint.json").write_text(json.dumps([
        {"id": "kit", "type": "ldk", "title": "Kit", "source": "sharepoint",
         "source_item_id": "f-kit"}]), encoding="utf-8")
    (tmp_path / "mirror" / "consensus.json").write_text(json.dumps([
        {"id": "spotlight", "type": "video", "source": "consensus",
         "title": "PTC NEXT - Spring 2026 - Codebeamer Demonstration Spotlight",
         "consensus_uuid": PLAYLIST_UUID, "web_url": f"https://play/{PLAYLIST_UUID}"},
        {"id": "spotlight-streams", "type": "video", "source": "consensus",
         "title": "PTC NEXT - Spring 2026 - Codebeamer Demonstration Spotlight Streams",
         "consensus_uuid": STREAMS_UUID, "web_url": f"https://play/{STREAMS_UUID}"},
        {"id": "reqif", "type": "video", "source": "consensus", "title": "Codebeamer REQIF",
         "consensus_uuid": "e47f83e9-e936-455d-805f-2908ba471a5e"},
    ]), encoding="utf-8")
    access.create_group("Editors", "", ["view_hub", "preview", "edit_metadata",
                                        "manage_collections"], ["editor@ptc.com"], "test")
    access.create_group("Metadata", "", ["view_hub", "edit_metadata"], ["meta@ptc.com"], "test")
    access.create_group("Curators", "", ["view_hub", "manage_collections"],
                        ["curator@ptc.com"], "test")
    return TestClient(app, base_url="http://localhost")


def make(client, **body):
    body = {"title": "Codebeamer Spotlight",
            "items": ["video-ai", "video-streams", "video-ipe"], **body}
    r = client.post("/api/collections", headers=EDITOR, json=body)
    assert r.status_code == 201, r.text
    return r.json()


def ids(client, **params):
    r = client.get("/api/assets", headers=ANN, params={"limit": 100, **params})
    return [a["id"] for a in r.json()["items"]]


# ─────────────────────────────────────────────── Advanced Video Demos
def test_only_editors_make_them_and_only_of_sharepoint_videos(client):
    r = client.post("/api/collections", headers=ANN, json={"title": "X", "items": []})
    assert r.status_code == 403
    for items in (["kit"], ["spotlight-streams"], ["nope"]):
        r = client.post("/api/collections", headers=EDITOR, json={"title": "X", "items": items})
        assert r.status_code == 422 and "SharePoint videos" in r.json()["detail"], items
    r = client.post("/api/collections", headers=EDITOR, json={"title": "  ", "items": []})
    assert r.status_code == 422 and "title" in r.json()["detail"]
    assert make(client)["id"] == "collection-codebeamer-spotlight"


def test_it_is_a_card_and_its_videos_say_so(client):
    c = make(client)
    card = next(a for a in client.get("/api/assets", headers=ANN,
                                      params={"q": "spotlight"}).json()["items"]
                if a["id"] == c["id"])
    assert card["type"] == "video" and card["source"] == "hub"
    assert card["collection"] == {"count": 3, "label": "Advanced Video Demo"}
    assert card["products"] == ["Codebeamer", "Windchill"]
    assert card["segment"] == "ALM" and card["duration_seconds"] == 360 + 291 + 172
    # Found by its videos' titles too.
    assert c["id"] in ids(client, q="streams")
    streams = client.get("/api/assets/video-streams", headers=ANN).json()
    assert streams["in_collections"] == [{"id": c["id"], "title": "Codebeamer Spotlight"}]
    make(client, title="Second", items=["video-streams"])
    streams = client.get("/api/assets/video-streams", headers=ANN).json()
    assert [x["title"] for x in streams["in_collections"]] == ["Codebeamer Spotlight", "Second"]


def test_the_video_type_filter_finds_them(client):
    """Video Type -> "Advanced Video Demo" lists the collections only
    (Liwei, 2026-11-29), and a stored Video Type still filters as before."""
    c = make(client)
    assert ids(client, type="video", depth="Advanced Video Demo") == [c["id"]]
    facets = client.get("/api/taxonomy", headers=ANN, params={"type": "video"}).json()
    assert [(f["value"], f["count"]) for f in facets["content_depths"]] == [("Advanced Video Demo", 1)]
    import backend.repositories.json_repo as jr
    assert jr._video_types({"content_depth": "Technical Overview"}) == ["Technical Overview"]
    # A filter value only: never a Video Type an editor can pick.
    from backend.models import VideoType
    assert "Advanced Video Demo" not in {v.value for v in VideoType}


def test_its_page_plays_each_video_and_counts_what_a_viewer_cannot_open(client, tmp_path):
    c = make(client)
    page = client.get(f"/api/collections/{c['id']}", headers=ANN).json()
    assert [(i["id"], i["play_item_id"]) for i in page["items"]] == [
        ("video-ai", "file-video-ai"), ("video-streams", "file-video-streams"),
        ("video-ipe", "file-video-ipe")]
    assert page["unavailable"] == 0 and page["may_edit"] is False and page["item_ids"] is None
    # Archived: out of the list, counted, and out of the card's facts.
    (tmp_path / "owned").mkdir(exist_ok=True)
    (tmp_path / "owned" / "archived.json").write_text(json.dumps({"video-ipe": {}}))
    page = client.get(f"/api/collections/{c['id']}", headers=ANN).json()
    assert [i["id"] for i in page["items"]] == ["video-ai", "video-streams"]
    assert page["unavailable"] == 1
    card = client.get(f"/api/assets/{c['id']}", headers=ANN).json()
    assert card["collection"]["count"] == 2 and card["products"] == ["Codebeamer"]
    editor = client.get(f"/api/collections/{c['id']}", headers=EDITOR).json()
    assert editor["may_edit"] is True and editor["item_ids"][-1] == "video-ipe"


def test_a_ptc_only_video_plays_only_for_whoever_opens_its_files(client, tmp_path):
    c = make(client)
    (tmp_path / "owned").mkdir(exist_ok=True)
    (tmp_path / "owned" / "content_access.json").write_text(json.dumps(
        {"video-ai": {"state": "internal"}}))
    partner = easyauth_headers("pat@partner.com")
    page = client.get(f"/api/collections/{c['id']}", headers=partner).json()
    first = next(i for i in page["items"] if i["id"] == "video-ai")
    assert first["play_item_id"] is None and first["files_locked"] is True
    mine = client.get(f"/api/collections/{c['id']}", headers=ANN).json()
    assert mine["items"][0]["play_item_id"] == "file-video-ai"


def test_reorder_rename_and_delete(client):
    c = make(client)
    r = client.patch(f"/api/collections/{c['id']}", headers=EDITOR, json={
        "title": "Renamed", "items": ["video-ipe", "video-ai"], "description": " Two. "})
    assert r.status_code == 200, r.text
    assert (r.json()["id"], r.json()["items"], r.json()["description"]) == \
        (c["id"], ["video-ipe", "video-ai"], "Two."), "the id stays when the title changes"
    assert client.patch(f"/api/collections/{c['id']}", headers=ANN,
                        json={"title": "x"}).status_code == 403
    assert client.delete(f"/api/collections/{c['id']}", headers=EDITOR).status_code == 204
    assert client.get(f"/api/collections/{c['id']}", headers=ANN).status_code == 404
    assert c["id"] not in ids(client)
    assert client.get("/api/assets/video-ai", headers=ANN).json()["in_collections"] == []


def test_standing_for_a_consensus_playlist_hides_it(client):
    assert "spotlight" in ids(client)
    c = make(client, consensus_uuid=f"https://play.goconsensus.com/{PLAYLIST_UUID.upper()}?x=1")
    assert c["consensus_uuid"] == PLAYLIST_UUID, "found inside a pasted link, lower case"
    assert "spotlight" not in ids(client)
    page = client.get(f"/api/collections/{c['id']}", headers=ANN).json()
    assert page["consensus_demo"]["url"] == f"https://play/{PLAYLIST_UUID}"
    # The Consensus demo's old Hub link opens the Advanced Video Demo.
    assert client.get("/api/assets/spotlight", headers=ANN).json()["id"] == c["id"]
    r = client.patch(f"/api/collections/{c['id']}", headers=EDITOR,
                     json={"consensus_uuid": "not an id"})
    assert r.status_code == 422


# ────────────────────────────────────────────────────── Consensus link
def test_linking_writes_the_column_and_hides_the_consensus_copy(client, fake):
    assert client.get("/api/assets/video-streams/consensus-link",
                      headers=ANN).status_code == 403
    form = client.get("/api/assets/video-streams/consensus-link", headers=EDITOR).json()
    assert form["current"] is None and form["suggested"] is True
    assert form["demos"][0]["uuid"] == STREAMS_UUID, "the playlist's part is suggested first"
    r = client.put("/api/assets/video-streams/consensus-link", headers=EDITOR,
                   json={"uuid": STREAMS_UUID})
    assert r.status_code == 200, r.text
    assert fake.writes == [("f-streams", {"ConsensusUUID": STREAMS_UUID}, '"7"')]
    assert fake.syncs == ["user:editor@ptc.com"]
    shown = client.get("/api/assets/video-streams", headers=ANN).json()
    assert shown["consensus_uuid"] == STREAMS_UUID, "before the sync has run"
    assert shown["consensus_demo"]["id"] == "spotlight-streams"
    assert "spotlight-streams" not in ids(client)
    assert client.get("/api/assets/spotlight-streams", headers=ANN).json()["id"] == "video-streams"
    # The picker still lists it, as linked here.
    found = client.get("/api/assets/video-streams/consensus-link", headers=EDITOR,
                       params={"q": STREAMS_UUID}).json()["demos"]
    assert [(d["uuid"], d["linked_to"]) for d in found] == [(STREAMS_UUID, "video-streams")]


def test_one_consensus_demo_links_one_video(client, fake):
    client.put("/api/assets/video-streams/consensus-link", headers=EDITOR,
               json={"uuid": STREAMS_UUID})
    r = client.put("/api/assets/video-ai/consensus-link", headers=EDITOR,
                   json={"uuid": STREAMS_UUID})
    assert r.status_code == 409 and "video-streams" in r.json()["detail"]
    assert len(fake.writes) == 1


def test_an_unknown_id_needs_force_and_unlink_clears(client, fake):
    unknown = "11111111-2222-3333-4444-555555555555"
    r = client.put("/api/assets/video-ai/consensus-link", headers=EDITOR, json={"uuid": unknown})
    assert r.status_code == 422 and "anyway" in r.json()["detail"] and not fake.writes
    r = client.put("/api/assets/video-ai/consensus-link", headers=EDITOR,
                   json={"uuid": unknown, "force": True})
    assert r.status_code == 200 and fake.writes[-1][1] == {"ConsensusUUID": unknown}
    assert client.get("/api/assets/video-ai", headers=ANN).json()["consensus_demo"] is None
    r = client.put("/api/assets/video-ai/consensus-link", headers=EDITOR, json={"uuid": ""})
    assert r.status_code == 200 and fake.writes[-1][1] == {"ConsensusUUID": ""}
    assert client.get("/api/assets/video-ai", headers=ANN).json()["consensus_uuid"] is None
    r = client.put("/api/assets/video-ai/consensus-link", headers=EDITOR, json={"uuid": "abc"})
    assert r.status_code == 422


def test_only_sharepoint_videos_link_and_only_where_the_column_exists(client, fake):
    for asset_id in ("kit", "reqif"):
        r = client.put(f"/api/assets/{asset_id}/consensus-link", headers=EDITOR,
                       json={"uuid": STREAMS_UUID})
        assert r.status_code == 422, asset_id
    fake.has_column = False
    r = client.put("/api/assets/video-ai/consensus-link", headers=EDITOR,
                   json={"uuid": STREAMS_UUID})
    assert r.status_code == 422 and "ConsensusUUID" in r.json()["detail"]
    assert not fake.writes


def test_changes_are_in_the_admin_log(client):
    from backend import admin_log
    for method, path in (("POST", "/api/collections"),
                         ("PATCH", "/api/collections/collection-x"),
                         ("PUT", "/api/assets/video-ai/consensus-link")):
        assert admin_log.WATCHED.search(path), path
    assert admin_log.category_of("/api/collections/collection-x") == "Advanced Video Demos"
    assert admin_log.category_of("/api/assets/video-ai/consensus-link") == "Consensus links"


def test_lists_have_their_own_permission(client, fake):
    """Manage Advanced Video Demos makes lists; Maintain content links a
    video to Consensus; neither does the other (Liwei, 2026-11-29)."""
    r = client.post("/api/collections", headers=METADATA, json={"title": "X", "items": []})
    assert r.status_code == 403
    assert client.get("/api/collections", headers=METADATA).json()["may_edit"] is False
    r = client.post("/api/collections", headers=CURATOR,
                    json={"title": "X", "items": ["video-ai"]})
    assert r.status_code == 201
    assert client.get("/api/collections", headers=CURATOR).json()["may_edit"] is True
    r = client.put("/api/assets/video-ai/consensus-link", headers=CURATOR,
                   json={"uuid": STREAMS_UUID})
    assert r.status_code == 403
    r = client.put("/api/assets/video-ai/consensus-link", headers=METADATA,
                   json={"uuid": STREAMS_UUID})
    assert r.status_code == 200, r.text
    assert "manage_collections" in access.PARTNER_NEVER


def test_it_alone_opens_admin_at_that_tab_only(client):
    s = client.get("/api/admin/session", headers=CURATOR).json()
    assert s["signed_in"] is True and "manage_collections" in s["permissions"]
    assert "view_admin" not in s["permissions"]
    assert client.get("/api/admin/overview", headers=CURATOR).status_code == 403
    assert client.get("/api/admin/session", headers=METADATA).json()["signed_in"] is False


def test_the_admin_list_says_what_each_holds(client, tmp_path):
    c = make(client, consensus_uuid=PLAYLIST_UUID)
    (tmp_path / "owned").mkdir(exist_ok=True)
    (tmp_path / "owned" / "archived.json").write_text(json.dumps({"video-ipe": {}}))
    row = client.get("/api/collections", headers=CURATOR).json()["items"][0]
    assert row["id"] == c["id"] and row["count"] == 3
    assert row["shown"] == 2 and row["unavailable"] == 1
    assert row["duration_seconds"] == 360 + 291
    assert row["consensus_demo"]["id"] == "spotlight"
    assert row["updated_by"] == "user:editor@ptc.com"


# ───────────────────────────────────────────────────────────── pure parts
def test_a_shown_card_plays_from_sharepoint_not_consensus():
    """The rule the front end keeps (cards.js previewUrl): a SharePoint video
    linked to Consensus is still played from SharePoint."""
    import pathlib
    js = pathlib.Path("static/js/hub/cards.js").read_text(encoding="utf-8")
    body = js.split("function previewUrl(a) {", 1)[1].split("}", 1)[0]
    assert "play.goconsensus.com" not in body


def test_a_gxc_video_links_but_hides_nothing():
    rows = [{"id": "gxc-1", "type": "video", "source": "sharepoint", "gxc": True,
             "consensus_uuid": STREAMS_UUID},
            {"id": "c", "type": "video", "source": "consensus", "consensus_uuid": STREAMS_UUID}]
    assert [r["id"] for r in cl.link(rows)] == ["gxc-1", "c"]


def test_suggestions_rank_a_playlist_part_by_its_words():
    demos = [{"consensus_uuid": "a", "title": "Codebeamer REQIF"},
             {"consensus_uuid": "b",
              "title": "PTC NEXT - Spring 2026 - Codebeamer Demonstration Spotlight Streams"}]
    assert [d["uuid"] for d in cl.suggestions("Codebeamer Streams", demos, {})] == ["b", "a"]


def test_the_demo_video_sync_reads_the_consensus_column():
    from backend.integrations.graph.video_sync import build_assets
    items = [{"id": "f1", "name": "Codebeamer Streams", "folder": {},
              "parentReference": {"path": "/drive/root:"},
              "listItem": {"fields": {"Demo_x0020_Type": "Video",
                                      "ConsensusUUID": STREAMS_UUID.upper()}}}]
    assets, _ = build_assets(items)
    assert assets[0].consensus_uuid == STREAMS_UUID


# ─────────────────────────────────── Admin -> Consensus links (2026-11-29)
BOSS = easyauth_headers("boss@ptc.com")


def test_the_admin_tab_shows_every_link_and_the_progress(client, fake):
    access.create_group("Admins", "", ["view_hub", "view_admin"], ["boss@ptc.com"], "test")
    for who in (ANN, CURATOR, METADATA):
        assert client.get("/api/admin/consensus-links", headers=who).status_code == 403
    client.put("/api/assets/video-streams/consensus-link", headers=EDITOR,
               json={"uuid": STREAMS_UUID})
    unknown = "11111111-2222-3333-4444-555555555555"
    r = client.put("/api/assets/video-ai/consensus-link", headers=EDITOR,
                   json={"uuid": unknown, "force": True})
    assert r.status_code == 200, r.text
    make(client, consensus_uuid=PLAYLIST_UUID)

    d = client.get("/api/admin/consensus-links", headers=BOSS).json()
    assert d["counts"] == {"videos": 3, "videos_linked": 2, "videos_gxc": 0,
                           "videos_gxc_linked": 0, "videos_archived": 0,
                           "lists": 1, "lists_linked": 1,
                           "demos": 3, "demos_linked": 2, "problems": 1,
                           "demos_complete": 2, "recordings": 3, "recordings_linked": 2,
                           "videos_left_out": {"divested": 0, "retired": 0, "hidden": 0},
                           "demos_left_out": {"divested": 0, "retired": 0, "hidden": 0}}
    v = {r["id"]: r for r in d["videos"]}
    assert v["video-streams"]["demo"]["id"] == "spotlight-streams"
    assert v["video-streams"]["problems"] == [], "every word of its title is in the demo's"
    assert v["video-ai"]["problems"] == ["unknown"] and v["video-ai"]["demo"] is None
    assert v["video-ipe"]["consensus_uuid"] is None
    lists = [r for r in d["videos"] if r["kind"] == "Advanced Video Demo"]
    assert lists[0]["demo"]["id"] == "spotlight"
    demos = {r["id"]: r for r in d["demos"]}
    assert [x["id"] for x in demos["spotlight-streams"]["linked_by"]] == ["video-streams"]
    assert demos["reqif"]["linked_by"] == []


def test_links_that_look_wrong_are_flagged_and_suggestions_skip_linked_demos():
    def uuid(ch):
        return ch * 8 + "-0000-0000-0000-" + "0" * 12
    demos = [{"id": "c-streams", "title": "Codebeamer Streams", "consensus_uuid": uuid("a")},
             {"id": "c-reqif", "title": "Codebeamer REQIF Import", "consensus_uuid": uuid("b")},
             {"id": "c-reqif2", "title": "Codebeamer REQIF Import and Export",
              "consensus_uuid": uuid("c")}]
    a, b = demos[0]["consensus_uuid"], demos[1]["consensus_uuid"]
    rows = [video("v1", "Creo Generative Design", "f1", [], 60, consensus_uuid=a),
            video("v2", "Codebeamer Streams", "f2", [], 60, consensus_uuid=a),
            video("v3", "Codebeamer REQIF Import", "f3", [], 60, consensus_uuid=b),
            video("v4", "Codebeamer REQIF Import", "f4", [], 60)]
    d = cl.overview(rows, demos)
    v = {r["id"]: r for r in d["videos"]}
    assert set(v["v1"]["problems"]) == {"titles_differ", "shared"}
    assert v["v1"]["shared_with"] == [{"id": "v2", "title": "Codebeamer Streams",
                                       "left_out": None}]
    assert v["v2"]["problems"] == ["shared"]
    assert v["v3"]["problems"] == []
    assert v["v4"]["suggestion"]["id"] == "c-reqif2", "the closer c-reqif is linked already"
    assert d["counts"]["demos_linked"] == 2 and d["counts"]["problems"] == 2


def test_the_quick_filter_never_drops_a_suggestion(monkeypatch):
    titles = ["Codebeamer Streams", "Creo 11 Part 1", "Creo 13 Part 1", "Windchill+ AI",
              "Tech Walkthrough No Audio - Engineering", "Tech Walkthrough Audio - Engineering",
              "PTC NEXT - Spring 2026 - Codebeamer Demonstration Spotlight Streams",
              "Onshape CAD Basics", "Onshap CAD Basic", "ServiceMax Field Service", "Vuforia Studio"]
    demos = [{"id": str(i), "title": t, "consensus_uuid": f"{i:08d}-0000-0000-0000-000000000000"}
             for i, t in enumerate(titles)]
    filtered = [cl.suggestions(t, demos, {}) for t in titles]
    monkeypatch.setattr(cl, "_could_reach", lambda *a: True)
    assert filtered == [cl.suggestions(t, demos, {}) for t in titles]


def test_the_consensus_side_counts_only_what_the_hub_lists(client, tmp_path):
    """Divested, retired and hidden Consensus demos never move to SharePoint:
    out of the progress and the suggestions (Liwei, 2026-11-30)."""
    access.create_group("Admins", "", ["view_hub", "view_admin"], ["boss@ptc.com"], "test")
    path = tmp_path / "mirror" / "consensus.json"
    demos = json.loads(path.read_text(encoding="utf-8"))
    demos += [{"id": "twx", "type": "video", "source": "consensus", "products": ["ThingWorx"],
               "title": "Windchill Integrated Product Engineering",
               "consensus_uuid": "22222222-0000-0000-0000-000000000000"},
              {"id": "gone", "type": "video", "source": "consensus", "title": "Codebeamer AI",
               "consensus_uuid": "33333333-0000-0000-0000-000000000000"}]
    path.write_text(json.dumps(demos), encoding="utf-8")
    (tmp_path / "owned").mkdir(exist_ok=True)
    (tmp_path / "owned" / "hidden.json").write_text(json.dumps({"gone": {"by": "x"}}),
                                                     encoding="utf-8")
    d = client.get("/api/admin/consensus-links", headers=BOSS).json()
    assert d["counts"]["demos"] == 3
    assert {r["id"] for r in d["demos"] if not r["left_out"]} == {
        "spotlight", "spotlight-streams", "reqif"}
    # ...and still there to look at, marked (Liwei, 2026-11-30).
    assert {r["id"]: r["left_out"] for r in d["demos"] if r["left_out"]} == {
        "twx": "divested", "gone": "hidden"}
    assert d["counts"]["demos_left_out"] == {"divested": 1, "retired": 0, "hidden": 1}
    v = {r["id"]: r for r in d["videos"]}
    assert v["video-ipe"]["suggestion"] is None, "the divested twin is never suggested"
    assert (v["video-ai"]["suggestion"] or {}).get("id") != "gone"
    # The link picker offers neither, except by a pasted uuid.
    pick = client.get("/api/assets/video-ipe/consensus-link", headers=EDITOR).json()
    assert "twx" not in {x["id"] for x in pick["demos"]}
    pick = client.get("/api/assets/video-ipe/consensus-link?q=windchill", headers=EDITOR).json()
    assert pick["demos"] == []
    pick = client.get("/api/assets/video-ipe/consensus-link",
                      params={"q": "22222222-0000-0000-0000-000000000000"}, headers=EDITOR).json()
    assert [x["id"] for x in pick["demos"]] == ["twx"]


def test_left_out_sharepoint_videos_are_listed_marked_and_never_counted(client, tmp_path):
    """Hidden, divested and retired videos come back to be looked at, with
    why; the progress, the checks tile and the suggestions leave them out,
    and a uuid one of them shares with a listed video is flagged."""
    access.create_group("Admins", "", ["view_hub", "view_admin"], ["boss@ptc.com"], "test")
    path = tmp_path / "mirror" / "demo_video.json"
    rows = json.loads(path.read_text(encoding="utf-8"))
    rows += [video("video-twx", "ThingWorx Basics", "f-twx", ["ThingWorx"], 60),
             video("video-hid", "Codebeamer Streams again", "f-hid", ["Codebeamer"], 60,
                   consensus_uuid=STREAMS_UUID),
             video("video-old", "Old video", "f-old", ["Codebeamer"], 60)]
    path.write_text(json.dumps(rows), encoding="utf-8")
    owned = tmp_path / "owned"
    owned.mkdir(exist_ok=True)
    (owned / "hidden.json").write_text(json.dumps({"video-hid": {"by": "x"}}), encoding="utf-8")
    identity = json.loads((owned / "identity.json").read_text(encoding="utf-8")) \
        if (owned / "identity.json").exists() else {}
    identity["video-old"] = {"source_item_id": "f-old", "retired_at": "2026-11-01T00:00:00"}
    (owned / "identity.json").write_text(json.dumps(identity), encoding="utf-8")
    client.put("/api/assets/video-streams/consensus-link", headers=EDITOR,
               json={"uuid": STREAMS_UUID})

    d = client.get("/api/admin/consensus-links", headers=BOSS).json()
    c = d["counts"]
    assert (c["videos"], c["videos_linked"]) == (3, 1)
    assert c["videos_left_out"] == {"divested": 1, "retired": 1, "hidden": 1}
    v = {r["id"]: r for r in d["videos"]}
    assert {i: v[i]["left_out"] for i in ("video-twx", "video-hid", "video-old")} == {
        "video-twx": "divested", "video-hid": "hidden", "video-old": "retired"}
    assert v["video-streams"]["left_out"] is None
    assert all(v[i]["suggestion"] is None for i in ("video-twx", "video-hid", "video-old"))
    assert v["video-hid"]["demo"]["id"] == "spotlight-streams", "its link is still checked"
    assert v["video-streams"]["problems"] == ["shared"]
    assert v["video-streams"]["shared_with"] == [
        {"id": "video-hid", "title": "Codebeamer Streams again", "left_out": "hidden"}]
    assert c["problems"] == 1, "only the listed video counts on the checks tile"
    demos = {r["id"]: r for r in d["demos"]}
    s = demos["spotlight-streams"]
    assert [x["id"] for x in s["linked_by"]] == ["video-streams"]
    assert [(x["id"], x["left_out"]) for x in s["left_out_links"]] == [("video-hid", "hidden")]
