"""Uploads through the Hub (2026-10-15): metadata first, new folders only,
files confirmed, review before listing. SharePoint is faked at the
upload_writer seam; the real calls are migration_writer's, proven earlier."""
from __future__ import annotations

import json
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from backend import access
from backend.auth import AuthMode
from backend.config import settings
from backend.integrations.graph import upload_writer as uw
from backend.services import upload_targets as ut
from tests.test_auth import easyauth_headers

BOSS = easyauth_headers("boss@ptc.com")          # administrator: uploads and reviews
ANN = easyauth_headers("ann@ptc.com")            # PTC employee: neither
PARTNER = easyauth_headers("p@partner.it")
MAKER = easyauth_headers("maker@ptc.com")        # creates demos, does not review

CHOICES = {"Segment": ["CAD", "PLM"], "Language": ["English", "German (Germany)"],
           "Owned_x0020_By": ["Technical Demonstration Development"],
           "VideoType": ["Technical Overview"], "VideoSubtype": ["Feature"],
           "products": ["Creo", "Windchill"]}


class FakeSharePoint:
    def __init__(self):
        self.folders = {"Existing Kit"}
        self.created, self.sessions, self.written, self.items = [], [], [], {}

    def install(self, monkeypatch):
        def resolve(client, spec, fresh=False):
            return uw.Target(spec=spec, site_id="s", drive_id="d-" + spec.key, list_id="l",
                             demo_content_type_id="0x0120", product_note_field="Product_0",
                             choices=CHOICES, terms=None)
        monkeypatch.setattr(uw, "resolve", resolve)
        monkeypatch.setattr(uw, "name_taken", lambda c, t, name: name in self.folders)

        def create_folder(c, t, name):
            self.folders.add(name)
            self.created.append((t.spec.library, name))
            return {"id": "folder-" + name.replace(" ", "-"), "webUrl": "https://sp/" + name}
        monkeypatch.setattr(uw, "create_folder", create_folder)
        monkeypatch.setattr(uw, "ensure_subfolders",
                            lambda c, t, folder, path: folder + "/" + "/".join(path.split("/")[:-1]))

        def session(c, t, parent, filename):
            self.sessions.append((parent, filename))
            return {"upload_url": "https://upload/" + filename, "expires": None}
        monkeypatch.setattr(uw, "upload_session", session)
        monkeypatch.setattr(uw, "file_item", lambda c, t, item_id: self.items.get(item_id) or {})
        monkeypatch.setattr(uw, "write_metadata",
                            lambda c, t, folder, fields, note: self.written.append((folder, fields)))
        self.previews = []
        monkeypatch.setattr(uw, "mark_preview",
                            lambda c, t, item_id: self.previews.append(item_id))
        import backend.routers.uploads as router
        monkeypatch.setattr(router, "get_graph_client", lambda: object())
        self.syncs = []
        monkeypatch.setattr(router, "_sync_soon", lambda repo, actor: self.syncs.append(actor))


@pytest.fixture
def sp(monkeypatch):
    fake = FakeSharePoint()
    fake.install(monkeypatch)
    return fake


@pytest.fixture
def client(tmp_path, monkeypatch, sp):
    from app import app
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    monkeypatch.setattr(settings, "auth_mode", AuthMode.EASYAUTH.value)
    monkeypatch.setattr(settings, "admin_username", "")
    monkeypatch.setattr(settings, "admin_password", "")
    monkeypatch.setattr(settings, "hub_admin_emails", "boss@ptc.com")
    (tmp_path / "mirror").mkdir()
    (tmp_path / "mirror" / "sharepoint.json").write_text("[]", encoding="utf-8")
    access.create_group("Makers", "", ["view_hub", "upload_content"], ["maker@ptc.com"], "test")
    return TestClient(app, base_url="http://localhost")


KIT = {"title": "Creo Sheetmetal Kit", "description": "Sheetmetal design end to end.",
       "products": ["Creo"], "segment": ["CAD"], "customer_facing": True,
       "contains_audio": False, "original_publish_date": "2026-09-01",
       "language": "English", "owned_by": "Technical Demonstration Development",
       "product_version": "Creo 12"}
FILES = [{"path": "Videos/Overview_CF.mp4", "size": 1000},
         {"path": "Script.docx", "size": 20}]


def start(client, values=KIT, files=FILES, who=MAKER, target="demo_catalog", kind="ldk"):
    return client.post("/api/uploads", json={"target": target, "kind": kind, "values": values,
                                             "files": files}, headers=who)


def upload_all(client, sp, record, who=MAKER):
    for i, f in enumerate(record["files"]):
        s = client.post(f"/api/uploads/{record['id']}/files/{i}/session", headers=who).json()
        assert s["upload_url"].startswith("https://upload/")
        item = f"item-{i}"
        sp.items[item] = {"id": item, "size": f["size"], "name": f["path"].rsplit("/", 1)[-1]}
        r = client.post(f"/api/uploads/{record['id']}/files/{i}/done", json={"item_id": item},
                        headers=who)
        assert r.status_code == 200, r.text


def test_metadata_is_required_before_anything_is_created(client, sp):
    r = start(client, values={**KIT, "description": "", "segment": [], "customer_facing": None})
    assert r.status_code == 422
    for word in ("Description", "Customer facing"):
        assert word in r.json()["detail"]
    # Product and Segment are optional (Serge, 2026-11-05).
    assert "Segment" not in r.json()["detail"]
    assert sp.created == [], "no folder for an incomplete form"


def test_a_demo_may_have_no_product_or_segment(client, sp):
    r = start(client, values={**KIT, "products": [], "segment": []})
    assert r.status_code < 300, r.text


def test_choices_come_from_the_library_and_dates_cannot_be_future(client, sp):
    future = (date.today() + timedelta(days=3)).isoformat()
    r = start(client, values={**KIT, "segment": ["Aerospace"], "original_publish_date": future})
    assert r.status_code == 422
    assert "Aerospace" in r.json()["detail"] and "future" in r.json()["detail"]


def test_an_existing_name_is_refused_never_merged(client, sp):
    r = start(client, values={**KIT, "title": "Existing Kit"})
    assert r.status_code == 409 and sp.created == []


def test_only_upload_content_starts_one_and_never_a_partner(client, sp):
    assert start(client, who=ANN).status_code == 403
    access.update_group(access.PARTNERS, "t", permissions=["view_hub", "upload_content"])
    assert start(client, who=PARTNER).status_code == 403, "partners never upload"


def test_a_video_upload_is_exactly_one_video(client, sp):
    video = {k: v for k, v in KIT.items() if k not in ("language", "owned_by")}
    video.update(title="Creo Teaser", video_type="Technical Overview", video_subtype="Feature")
    r = start(client, values=video, target="demo_video", kind="video", files=FILES)
    assert r.status_code == 422 and "exactly one video" in r.json()["detail"]
    r = start(client, values=video, target="demo_video", kind="video",
              files=[{"path": "Creo Teaser.mp4", "size": 10}])
    assert r.status_code == 201 and sp.created == [("Demo Video", "Creo Teaser")]


def test_the_whole_flow_publishes_at_once(client, sp, tmp_path):
    """No review (Liwei, 2026-10-28): finishing publishes the demo."""
    r = start(client)
    assert r.status_code == 201, r.text
    record = r.json()
    assert sp.created == [("Demo Catalog", "Creo Sheetmetal Kit")]
    assert client.post(f"/api/uploads/{record['id']}/finish", headers=MAKER).status_code == 422, \
        "not before every file is in"
    upload_all(client, sp, record)
    assert sp.sessions[0] == ("folder-Creo-Sheetmetal-Kit/Videos", "Overview_CF.mp4"), \
        "sub-folders kept"
    done = client.post(f"/api/uploads/{record['id']}/finish", headers=MAKER).json()
    assert done["status"] == "published"
    folder, fields = sp.written[0]
    assert fields["Demo_x0020_Type"] == "Live Demo Kit" and fields["Segment"] == ["CAD"]
    assert fields["DocumentSetDescription"] == KIT["description"]
    assert fields["OriginalPublishDate"] == "2026-09-01T00:00:00Z", \
        "the Demo Catalog's own column since 2026-10-15; the sync reads it"
    assert not (tmp_path / "owned" / "publish_dates.json").exists()

    # Indexed by a sync, it is in everyone's lists.
    (tmp_path / "mirror" / "sharepoint.json").write_text(json.dumps([
        {"id": "creo-sheetmetal-kit", "type": "ldk", "title": "Creo Sheetmetal Kit",
         "products": ["Creo"], "source_item_id": folder, "uploaded_at": "2026-09-01"}]),
        encoding="utf-8")
    ids = [a["id"] for a in client.get("/api/assets", headers=ANN).json()["items"]]
    assert ids == ["creo-sheetmetal-kit"]
    assert client.post(f"/api/uploads/{record['id']}/send-back", json={"note": "x"},
                       headers=BOSS).status_code in (404, 405), "no send-back any more"


def _left_from_before(client, sp, sent_back=False):
    """An upload finished before review was removed: waiting, or sent back."""
    from backend.deps import build_repo
    from backend.services import uploads
    record = start(client).json()
    upload_all(client, sp, record)
    repo = build_repo()
    uploads.submit(repo, record["id"], "user:maker@ptc.com", task=False)
    if sent_back:
        uploads.send_back(repo, record["id"], "user:boss@ptc.com", "Segment should be PLM")
    return record


def test_an_upload_left_waiting_is_published_by_hand(client, sp, tmp_path):
    record = _left_from_before(client, sp)
    (tmp_path / "mirror" / "sharepoint.json").write_text(json.dumps([
        {"id": "creo-sheetmetal-kit", "type": "ldk", "title": "Creo Sheetmetal Kit",
         "products": ["Creo"], "source_item_id": sp.written[0][0] if sp.written else
         "folder-Creo-Sheetmetal-Kit", "uploaded_at": "2026-09-01"}]), encoding="utf-8")
    assert client.post(f"/api/uploads/{record['id']}/publish", json={},
                       headers=MAKER).status_code == 403, "Review content publishes it"
    published = client.post(f"/api/uploads/{record['id']}/publish", json={}, headers=BOSS)
    assert published.json()["status"] == "published"


def test_an_upload_left_sent_back_is_corrected_and_published(client, sp):
    record = _left_from_before(client, sp, sent_back=True)
    renamed = client.post(f"/api/uploads/{record['id']}/resubmit",
                          json={"values": {**KIT, "title": "New Name"}}, headers=MAKER)
    assert renamed.status_code == 422, "the title is the folder name"
    again = client.post(f"/api/uploads/{record['id']}/resubmit",
                        json={"values": {**KIT, "segment": ["PLM"]}}, headers=MAKER).json()
    assert again["status"] == "published" and sp.written[-1][1]["Segment"] == ["PLM"]


def test_a_file_that_did_not_arrive_whole_is_refused(client, sp):
    record = start(client).json()
    client.post(f"/api/uploads/{record['id']}/files/0/session", headers=MAKER)
    sp.items["short"] = {"id": "short", "size": 999, "name": "Overview_CF.mp4"}
    r = client.post(f"/api/uploads/{record['id']}/files/0/done", json={"item_id": "short"},
                    headers=MAKER)
    assert r.status_code == 422


def _done(client, record, index, item):
    return client.post(f"/api/uploads/{record['id']}/files/{index}/done",
                       json={"item_id": item["id"]}, headers=MAKER)


def test_an_office_file_may_change_size_on_arrival(client, sp):
    """SharePoint writes the columns into it (2,825,417 -> 2,844,010 bytes,
    measured 2026-12-31); the same difference in a video is a broken file."""
    record = start(client).json()
    sp.items["doc"] = {"id": "doc", "size": 29, "name": "Script.docx"}
    assert _done(client, record, 1, sp.items["doc"]).status_code == 200
    sp.items["empty"] = {"id": "empty", "size": 0, "name": "Script.docx"}
    assert _done(client, record, 1, sp.items["empty"]).status_code == 422
    sp.items["other"] = {"id": "other", "size": 20, "name": "Other.docx"}
    assert _done(client, record, 1, sp.items["other"]).status_code == 422
    sp.items["video"] = {"id": "video", "size": 1009, "name": "Overview_CF.mp4"}
    assert _done(client, record, 0, sp.items["video"]).status_code == 422


def _taken(monkeypatch, there):
    from backend.integrations.graph.client import GraphError

    def session(c, t, parent, filename):
        raise GraphError("HTTP 409 nameAlreadyExists")
    monkeypatch.setattr(uw, "upload_session", session)
    monkeypatch.setattr(uw, "file_at", lambda c, t, parent, filename: there)


def test_a_file_in_sharepoint_but_never_confirmed_is_confirmed_not_sent_again(client, sp, monkeypatch):
    record = start(client).json()
    sp.items["there"] = {"id": "there", "size": 29, "name": "Script.docx"}
    _taken(monkeypatch, sp.items["there"])
    r = client.post(f"/api/uploads/{record['id']}/files/1/session", headers=MAKER)
    assert r.status_code == 200
    assert (r.json()["upload_url"], r.json()["item_id"]) == (None, "there")
    assert _done(client, record, 1, sp.items["there"]).json()["files"][1]["done"] is True


def test_another_file_of_that_name_is_neither_taken_nor_overwritten(client, sp, monkeypatch):
    record = start(client).json()
    _taken(monkeypatch, {"id": "x", "size": 7, "name": "Overview_CF.mp4"})
    r = client.post(f"/api/uploads/{record['id']}/files/0/session", headers=MAKER)
    assert r.status_code == 409 and "Overview_CF.mp4" in r.json()["detail"]


def test_uploads_are_in_the_admin_log(client, sp):
    record = start(client).json()
    upload_all(client, sp, record)
    client.post(f"/api/uploads/{record['id']}/finish", headers=MAKER)
    log = client.get("/api/admin/admin-log?category=Uploads", headers=BOSS).json()
    actions = [e["action"] for e in log["items"]]
    assert actions[0] == "Finished an upload" and actions[-1] == "Started an upload"


def test_a_future_library_is_one_entry():
    """The interface for libraries added later: an entry in TARGETS."""
    assert set(ut.TARGETS) == {"demo_catalog", "demo_video"}
    with pytest.raises(ut.UploadInvalid):
        ut.target("documents")


def test_a_target_can_be_pointed_at_a_test_library(monkeypatch):
    monkeypatch.setattr(settings, "upload_library_overrides", "demo_video=Gallery_Brightcove_Test")
    assert ut.target("demo_video").library == "Gallery_Brightcove_Test"
    assert ut.target("demo_catalog").library == "Demo Catalog"
    monkeypatch.setattr(settings, "upload_library_overrides", "demo_video=Documents")
    with pytest.raises(ut.UploadInvalid):
        ut.target("demo_video")


def test_product_terms_are_gathered_from_the_library_when_the_term_store_is_closed():
    """2026-10-15: the term store answers 404 to this app, so the products a
    Demo Catalog upload may carry are the terms its demos already use."""
    class Client:
        def _paged(self, url, params):
            yield {"listItem": {"fields": {"Product": [
                {"Label": "Creo Parametric", "TermGuid": "g-1"},
                {"Label": "Windchill PDMLink", "TermGuid": "g-2"}]}}}
            yield {"listItem": {"fields": {"Product": [{"Label": "Creo Parametric",
                                                        "TermGuid": "g-1"}]}}}
            yield {"listItem": {"fields": {}}}
    terms = uw.harvest_terms(Client(), "drive")
    assert terms.labels() == ["Creo Parametric", "Windchill PDMLink"]
    assert terms.get("creo parametric") == ("Creo Parametric", "g-1")


def test_destinations_list_sharepoint_and_the_platforms_still_to_come(client, sp):
    body = client.get("/api/uploads/targets", headers=BOSS).json()
    assert [(p["key"], p["available"]) for p in body["platforms"]] == [
        ("sharepoint", True), ("consensus", False), ("brightcove", False)]
    assert {t["platform"] for t in body["targets"]} == {"sharepoint"}


TWO_VIDEOS = [{"path": "Overview_CF.mp4", "size": 10}, {"path": "Training/Walkthrough.mp4", "size": 20},
              {"path": "Script.docx", "size": 5}]


def test_several_videos_need_a_chosen_preview_which_is_ticked_in_sharepoint(client, sp):
    r = start(client, files=TWO_VIDEOS)
    assert r.status_code == 422 and "preview" in r.json()["detail"]
    assert sp.created == [], "nothing created without the choice"
    r = client.post("/api/uploads", json={"target": "demo_catalog", "kind": "ldk", "values": KIT,
                                          "files": TWO_VIDEOS, "preview": "Training/Walkthrough.mp4"},
                    headers=MAKER)
    assert r.status_code == 201 and r.json()["preview"] == "Training/Walkthrough.mp4"
    record = r.json()
    upload_all(client, sp, record)
    client.post(f"/api/uploads/{record['id']}/finish", headers=MAKER)
    assert sp.previews == ["item-1"], "PreviewVideo ticked on the chosen file only"


def test_one_video_is_the_preview_without_asking(client, sp):
    record = start(client).json()
    assert record["preview"] == "Videos/Overview_CF.mp4"


def test_a_product_no_longer_sold_is_refused_with_the_reason(client, sp):
    """2026-10-15: a test kit with Kepware+ among its products was created and
    published, and never appeared -- the Hub lists nothing touching a divested
    product. The form no longer offers them; the server says why."""
    r = start(client, values={**KIT, "products": ["Creo", "Kepware+", "KEPServerEX"]})
    assert r.status_code == 422 and "Kepware+" in r.json()["detail"]
    assert "no longer sold" in r.json()["detail"] and sp.created == []


def test_retired_segments_are_not_offered():
    from backend.services import taxonomy
    assert {"IoT", "AR", "SCO"} <= taxonomy.RETIRED_SEGMENTS


def test_publishing_a_demo_the_hub_has_not_read_yet_asks_for_a_sync(client, sp):
    record = _left_from_before(client, sp)
    asked = len(sp.syncs)
    client.post(f"/api/uploads/{record['id']}/publish", json={}, headers=BOSS)
    assert len(sp.syncs) == asked + 1, "not indexed yet: publishing asks again"


def test_index_now_is_for_the_reviewer_or_the_uploader(client, sp):
    record = start(client).json()
    assert client.post(f"/api/uploads/{record['id']}/index", headers=ANN).status_code == 403
    assert client.post(f"/api/uploads/{record['id']}/index", headers=BOSS).json() == {"queued": True}


def test_there_is_no_create_without_review_permission_any_more():
    """2026-10-28: every upload publishes, so the permission went."""
    assert "publish_without_review" not in access.ALL


def test_every_answer_says_where_the_demo_is(client, sp, tmp_path, monkeypatch):
    """Seb, 2026-10-16: the API returns the SharePoint URL and the Hub URL.
    The Hub link is permanent: My demos until the Hub has read the folder,
    the demo's page from then on."""
    monkeypatch.setattr(settings, "custom_domain", "tmh.ptcxc.com")
    record = start(client).json()
    assert record["sharepoint_url"] == "https://sp/Creo Sheetmetal Kit"
    assert record["hub_url"] == f"https://tmh.ptcxc.com/demo/upload/{record['id']}"
    assert (record["asset_id"], record["asset_url"]) == (None, None), "not read yet"
    upload_all(client, sp, record)
    done = client.post(f"/api/uploads/{record['id']}/finish", headers=MAKER).json()
    assert done["hub_url"] == record["hub_url"] and done["sharepoint_url"]
    link = client.get(f"/demo/upload/{record['id']}", headers=MAKER, follow_redirects=False)
    assert (link.status_code, link.headers["location"]) == (302, "/#/upload")

    folder = sp.written[0][0]
    (tmp_path / "mirror" / "sharepoint.json").write_text(json.dumps([
        {"id": "creo-sheetmetal-kit", "type": "ldk", "title": "Creo Sheetmetal Kit",
         "products": ["Creo"], "source_item_id": folder}]), encoding="utf-8")
    [mine] = client.get("/api/uploads?mine=true", headers=MAKER).json()
    assert mine["asset_url"] == "https://tmh.ptcxc.com/#/asset/creo-sheetmetal-kit"
    link = client.get(f"/demo/upload/{record['id']}", headers=MAKER, follow_redirects=False)
    assert link.headers["location"] == "/#/asset/creo-sheetmetal-kit"
    assert client.get("/demo/upload/nope", headers=MAKER,
                      follow_redirects=False).headers["location"] == "/"



# ── A15: a video's subtype follows its type (Seb via Liwei, 2026-10-27) ──────
def test_the_subtype_follows_the_type():
    rules = ut.video_rules
    assert rules({"video_type": "Technical Teaser", "video_subtype": "Social"})[1] == []
    assert "not one of" in rules({"video_type": "Technical Teaser",
                                  "video_subtype": "Feature"})[1][0]
    assert "required" in rules({"video_type": "Experience Asset"})[1][0]
    other, problems = rules({"video_type": "Other", "video_subtype": "Feature",
                             "named_customer": "ACME"})
    assert problems == [] and other["video_subtype"] == "N/A" and "named_customer" not in other


def test_a_customer_video_names_its_customer_and_no_other_does():
    rules = ut.video_rules
    assert "Named customer" in rules({"video_type": "Technical Walkthrough",
                                      "video_subtype": "Customer"})[1][0]
    ok, problems = rules({"video_type": "Technical Overview", "video_subtype": "Customer",
                          "named_customer": "Bobcat"})
    assert problems == [] and ok["named_customer"] == "Bobcat"
    moved, _ = rules({"video_type": "Technical Overview", "video_subtype": "Feature",
                      "named_customer": "Bobcat"}, before={"named_customer": "Bobcat"})
    assert moved["named_customer"] == "", "cleared when it stops being a customer video"


def test_release_stays_on_the_videos_that_have_it_and_is_not_offered():
    before = {"video_type": "Technical Overview", "video_subtype": "Release"}
    assert ut.video_rules(dict(before), before=before)[1] == []
    assert ut.video_rules(dict(before))[1], "not for a new video"
    sub = next(f for f in ut.DEMO_VIDEO.fields if f.key == "video_subtype")
    vtype = next(f for f in ut.DEMO_VIDEO.fields if f.key == "video_type")
    choices = {"VideoSubtype": ["Feature", "Release", "N/A"],
               "VideoType": ["Technical Overview", "Presenter Support", "Experience Asset"]}
    assert ut.offered(sub, choices) == ["Feature"]
    assert ut.offered(vtype, choices) == ["Technical Overview", "Experience Asset"]


def test_the_product_terms_a_sync_saw_are_kept_for_the_form(tmp_path, monkeypatch):
    """2026-10-27: reading them from ~770 folders took 10-14 s per cold form."""
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    assert uw.saved_terms() is None
    items = [{"folder": {}, "listItem": {"fields": {"Product": [
        {"Label": "Creo Parametric", "TermGuid": "g1"}, {"Label": "Windchill", "TermGuid": "g2"}]}}},
        {"folder": {}, "listItem": {"fields": {"Product": [{"Label": "Creo Parametric",
                                                           "TermGuid": "g1"}]}}}]
    uw.save_terms(uw.terms_from_items(items))
    terms = uw.saved_terms()
    assert sorted(terms.labels()) == ["Creo Parametric", "Windchill"]
    assert terms.get("creo parametric") == ("Creo Parametric", "g1")


def test_one_left_from_before_can_be_cancelled_by_a_reviewer(client, sp):
    """2026-10-28: a test kit left waiting by an API token nobody uses again
    -- someone with Review content clears it; nobody else can."""
    record = _left_from_before(client, sp)
    other = easyauth_headers("other@ptc.com")
    access.create_group("Makers too", "", ["view_hub", "upload_content"], ["other@ptc.com"], "t")
    assert client.post(f"/api/uploads/{record['id']}/cancel", headers=other).status_code == 422
    assert client.post(f"/api/uploads/{record['id']}/cancel", headers=ANN).status_code == 403
    done = client.post(f"/api/uploads/{record['id']}/cancel", headers=BOSS).json()
    assert done["status"] == "cancelled"
    waiting = client.get("/api/uploads?status=pending,sent_back", headers=BOSS).json()
    assert waiting == [], "nothing left: the Admin card goes"


def _synced(tmp_path, folder_id, title="IPE DPT TCC LDK", asset_id="ipe-dpt-tcc-ldk"):
    (tmp_path / "mirror" / "sharepoint.json").write_text(json.dumps([
        {"id": asset_id, "type": "ldk", "title": title, "products": ["Codebeamer"],
         "source_item_id": folder_id, "uploaded_at": "2026-12-09"}]), encoding="utf-8")


def test_a_cancelled_upload_finished_by_hand_in_sharepoint_is_listed(client, sp, tmp_path):
    """2026-12-14: Scott Thompson cancelled "IPE DPT TCC LDK" two minutes in,
    then put its files and columns in by hand; the synced demo was out of
    every list and search, for good. A cancelled upload hides nothing."""
    record = start(client, values={**KIT, "title": "IPE DPT TCC LDK"}).json()
    done = client.post(f"/api/uploads/{record['id']}/cancel", headers=MAKER).json()
    assert done["status"] == "cancelled"
    assert sp.written == [], "cancelled before Finish: no Demo Type in SharePoint"
    _synced(tmp_path, record["folder_id"])
    listed = client.get("/api/assets", headers=ANN).json()["items"]
    assert [a["id"] for a in listed] == ["ipe-dpt-tcc-ldk"]
    assert listed[0].get("upload_review") is None, "no 'Not published' pill"
    found = client.get("/api/assets", params={"q": "TCC LDK"}, headers=ANN).json()["items"]
    assert [a["id"] for a in found] == ["ipe-dpt-tcc-ldk"]
    assert client.get("/api/assets/ipe-dpt-tcc-ldk", headers=ANN).status_code == 200


def test_a_cancelled_mark_left_in_the_file_hides_nothing_and_waiting_still_does(
        client, sp, tmp_path):
    """Production's upload_review.json still says "cancelled" for that folder
    (written by the code before 2026-12-14); only waiting uploads hide."""
    owned = tmp_path / "owned"
    owned.mkdir(exist_ok=True)
    (owned / "upload_review.json").write_text(json.dumps(
        {"folder-cancelled": {"status": "cancelled", "upload": "u1"},
         "folder-waiting": {"status": "pending", "upload": "u2"}}), encoding="utf-8")
    (tmp_path / "mirror" / "sharepoint.json").write_text(json.dumps([
        {"id": "finished-by-hand", "type": "ldk", "title": "Finished By Hand",
         "products": ["Creo"], "source_item_id": "folder-cancelled", "uploaded_at": "2026-12-09"},
        {"id": "still-waiting", "type": "ldk", "title": "Still Waiting",
         "products": ["Creo"], "source_item_id": "folder-waiting", "uploaded_at": "2026-12-09"}]),
        encoding="utf-8")
    ids = [a["id"] for a in client.get("/api/assets", headers=ANN).json()["items"]]
    assert ids == ["finished-by-hand"]
    assert client.get("/api/assets/still-waiting", headers=ANN).status_code == 404


# ───────────────────────────── several at once (bulk, 2026-11-25)
VIDEO = {k: v for k, v in KIT.items() if k not in ("language", "owned_by")}
VIDEO.update(video_type="Technical Overview", video_subtype="Feature")


def item(title, file=None, **values):
    return {"target": "demo_video", "kind": "video", "values": {**VIDEO, "title": title, **values},
            "files": [{"path": file or f"{title}.mp4", "size": 10}]}


def test_a_batch_is_checked_row_by_row_and_nothing_is_created(client, sp):
    r = client.post("/api/uploads/check", headers=MAKER, json={"items": [
        item("AI Portfolio Clip - Windchill - AI Assistant"),
        item("Existing Kit"),
        item("Bad: title"),
        item("No description", description=""),
        item("Pigeons", products=["Pigeon CAD"]),
    ]})
    assert r.status_code == 200, r.text
    rows = r.json()["items"]
    assert r.json()["ok"] is False
    assert rows[0] == {"ok": True, "problems": [],
                       "folder_name": "AI Portfolio Clip - Windchill - AI Assistant"}
    assert "already exists" in rows[1]["problems"][0]
    assert "Title cannot contain" in rows[2]["problems"][0]
    assert "Description is required" in rows[3]["problems"][0]
    assert "Pigeon CAD" in rows[4]["problems"][0]
    assert sp.created == [] and sp.sessions == [], "a check creates nothing"


def test_two_rows_with_the_same_folder_are_both_refused(client, sp):
    r = client.post("/api/uploads/check", headers=MAKER, json={"items": [
        item("Creo AI Render", "a.mp4"), item("Creo  AI Render", "b.mp4"), item("Other")]})
    rows = r.json()["items"]
    assert [x["ok"] for x in rows] == [False, False, True]
    assert "row 2" in rows[0]["problems"][0] and "row 1" in rows[1]["problems"][0]


def test_a_clean_batch_passes_and_each_row_is_then_created_as_usual(client, sp):
    batch = [item("Clip one"), item("Clip two")]
    r = client.post("/api/uploads/check", headers=MAKER, json={"items": batch})
    assert r.json()["ok"] is True
    for b in batch:
        assert client.post("/api/uploads", json=b, headers=MAKER).status_code == 201
    assert [n for _, n in sp.created] == ["Clip one", "Clip two"]


def test_checking_a_batch_needs_upload_permission(client, sp):
    assert client.post("/api/uploads/check", headers=ANN,
                       json={"items": [item("x")]}).status_code == 403
    assert client.post("/api/uploads/check", headers=MAKER, json={"items": []}).status_code == 422


# ───────────────────── a multi-video upload's Demo owner (Liwei, 2026-11-29)
@pytest.fixture
def owner_column(monkeypatch, sp):
    """The library has DemoOwner, as Demo Video does."""
    from dataclasses import replace
    real = uw.resolve
    monkeypatch.setattr(uw, "resolve", lambda c, spec, fresh=False:
                        replace(real(c, spec, fresh), has_demo_owner=True))


def created_owner(client, sp, body):
    """Create one video end to end; the DemoOwner written, or None."""
    from backend.services import upload_targets as ut
    r = client.post("/api/uploads", json=body, headers=MAKER)
    assert r.status_code == 201, r.text
    upload_all(client, sp, r.json())
    assert client.post(f"/api/uploads/{r.json()['id']}/finish", headers=MAKER).status_code == 200
    return sp.written[-1][1].get(ut.OWNER_COLUMN)


def test_a_batch_row_with_a_demo_owner_gets_that_owner(client, sp, owner_column):
    body = {**item("Clip one"), "batch": True, "demo_owner": " Seb.Bergner@PTC.com "}
    assert created_owner(client, sp, body) == "seb.bergner@ptc.com"


def test_a_batch_row_without_one_has_no_owner_not_the_uploader(client, sp, owner_column):
    """Its segment's owners answer for it (Admin -> Report owners)."""
    assert created_owner(client, sp, {**item("Clip two"), "batch": True}) is None


def test_a_single_upload_is_still_the_uploaders(client, sp, owner_column):
    assert created_owner(client, sp, item("Clip three")) == "maker@ptc.com"


def test_a_demo_owner_outside_ptc_is_refused_by_the_check(client, sp):
    r = client.post("/api/uploads/check", headers=MAKER, json={"items": [
        {**item("Clip four"), "batch": True, "demo_owner": "someone@partner.it"},
        {**item("Clip five"), "batch": True, "demo_owner": "not an address"},
        {**item("Clip six"), "batch": True, "demo_owner": "jane.doe@ptc.com"}]})
    rows = r.json()["items"]
    assert [x["ok"] for x in rows] == [False, False, True]
    assert "Demo owner: a PTC email address." in rows[0]["problems"][0]
    assert sp.created == []
