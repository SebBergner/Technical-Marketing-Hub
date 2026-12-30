"""Creating an XDK on the upload page (2026-12-30; docs/xdk-upload-design-
2026-12-30.md): each part in its place, PTC Only always, the launch link kept
out of the upload's record, and the people who can create one see it."""
from __future__ import annotations

import json

import pytest

from backend import access, admin_log
from backend.config import settings
from backend.integrations.graph import upload_writer as uw
from backend.services import upload_targets as ut
from backend.services import xdk
from tests.test_auth import easyauth_headers
from tests.test_uploads import (ANN, BOSS, KIT, MAKER, client, sp,  # noqa: F401
                                start as start_kit, upload_all)

XDP = "https://xdp-hub.ptcxc.com/launch/demo-app?s=SECRET-TOKEN"
VALUES = {k: v for k, v in KIT.items() if k not in ("customer_facing", "contains_audio")}
VALUES["title"] = "Demo - XDK"
FILES = [{"path": "Hub thumbnail.jpg", "size": 30},
         {"path": "Talk_Track.docx", "size": 20},
         {"path": "Interactive script (HTML)/Script.zip", "size": 40},
         {"path": "clips/Market/Market_1.1.mp4", "size": 5},
         {"path": "clips/Service_5.5.mp4", "size": 6},
         {"path": "Walkthrough.mp4", "size": 100},
         {"path": "app/Build 2.2.zip", "size": 7_000_000_000},
         {"path": "app/README.md", "size": 3}]


@pytest.fixture
def makers(client):  # noqa: F811
    """Create new demo, as Team Member has it: with PTC Only access."""
    access.create_group("Kit makers", "", ["view_hub", "upload_content", "access_internal"],
                        ["maker@ptc.com"], "test")
    return client


def create(client, who=MAKER, **body):  # noqa: F811
    body = {"target": "demo_catalog", "kind": "xdk", "values": VALUES, "files": FILES,
            "thumbnail": "Hub thumbnail.jpg", **body}
    return client.post("/api/uploads", json=body, headers=who)


def kinds(client, who):  # noqa: F811
    targets = client.get("/api/uploads/targets", headers=who).json()["targets"]
    return next(t for t in targets if t["key"] == "demo_catalog")["kinds"]


def sync(tmp_path, folder, title="Demo - XDK", type_="xdk"):
    """The mirror as a sync leaves it, with the new folder and another demo."""
    (tmp_path / "mirror" / "sharepoint.json").write_text(json.dumps([
        {"id": "demo-xdk", "type": type_, "title": title, "products": ["Creo"],
         "source_item_id": folder},
        {"id": "demo-vdk", "type": "vdk", "title": "Demo VDK", "products": ["Creo"],
         "source_item_id": "F-VDK"}]), encoding="utf-8")


# ─────────────────────────────────────────────────────────── the form

def test_the_form_offers_the_kind_and_says_what_it_does_not_ask(makers):
    kind = next(k for k in kinds(makers, MAKER) if k["key"] == "xdk")
    assert kind["not_asked"] == ["customer_facing", "contains_audio"]
    assert next(k for k in kinds(makers, MAKER) if k["key"] == "ldk")["not_asked"] == []
    layout = makers.get("/api/uploads/targets", headers=MAKER).json()["xdk_layout"]
    assert (layout["clips"], layout["app"], layout["script"]) == (
        "clips", "app", "Interactive script (HTML)")


def test_someone_without_ptc_only_access_is_not_offered_it_and_is_refused(makers, sp, monkeypatch):  # noqa: F811
    import backend.routers.uploads as router
    monkeypatch.setattr(router, "kits_for", lambda user: False)
    assert "xdk" not in [k["key"] for k in kinds(makers, MAKER)]
    assert create(makers).status_code == 403 and sp.created == []


def test_the_staging_site_is_told_by_its_own_domain(makers, monkeypatch):
    def staging():
        return makers.get("/api/uploads/targets", headers=MAKER).json()["staging"]
    assert staging() is False
    monkeypatch.setattr(settings, "custom_domain", "dev-tmh.ptcxc.com")
    assert settings.is_staging
    monkeypatch.setattr(settings, "custom_domain", "tmh.ptcxc.com")
    assert not settings.is_staging


def test_a_library_without_the_demo_type_still_takes_the_other_kinds(makers, sp, monkeypatch):  # noqa: F811
    whole = uw.resolve

    def resolve(client, spec, fresh=False):  # noqa: F811
        target = whole(client, spec, fresh)
        target.absent_kinds = ("xdk",)
        return target
    monkeypatch.setattr(uw, "resolve", resolve)
    assert [k["key"] for k in kinds(makers, MAKER)] == ["ldk", "vdk"]
    assert create(makers).status_code == 422
    assert start_kit(makers).status_code == 201


# ─────────────────────────────────────────────────────────── creating one

def test_an_xdk_from_the_form_to_sharepoint(makers, sp, monkeypatch):  # noqa: F811
    ticked = []
    monkeypatch.setattr(uw, "mark_thumbnail", lambda c, t, item: ticked.append(item))
    r = create(makers)
    assert r.status_code == 201, r.text
    record = r.json()
    assert record["internal"] is True and record["values"]["customer_facing"] is False
    assert record["preview"] == "Walkthrough.mp4", "the only long video; a clip never previews"
    upload_all(makers, sp, record)
    assert ("folder-Demo---XDK/clips/Market", "Market_1.1.mp4") in sp.sessions, "sub-folders kept"
    done = makers.post(f"/api/uploads/{record['id']}/finish", headers=MAKER)
    assert done.status_code == 200 and done.json()["status"] == "published"
    _, fields = sp.written[0]
    assert fields["Demo_x0020_Type"] == "Experiential Demo Kit"
    assert fields["Customer_x0020_Facing"] is False
    assert "Contains_x0020_Audio" not in fields, "not asked, so nothing is stated"
    assert sp.previews == ["item-5"] and ticked == ["item-0"]


def test_customer_facing_cannot_be_sent_as_yes(makers):
    record = create(makers, values={**VALUES, "customer_facing": True}).json()
    assert record["values"]["customer_facing"] is False


def test_a_kit_needs_neither_thumbnail_script_nor_video(makers):
    r = create(makers, files=[{"path": "Slides.pdf", "size": 9}], thumbnail=None)
    assert r.status_code == 201 and r.json()["preview"] is None


def test_two_long_videos_need_a_choice_and_a_clip_is_not_one(makers):
    files = FILES + [{"path": "Training.mp4", "size": 50}]
    assert "preview" in create(makers, files=files).json()["detail"]
    assert create(makers, files=files, preview="clips/Service_5.5.mp4").status_code == 422
    assert create(makers, files=files, preview="Training.mp4").status_code == 201


@pytest.mark.parametrize("path, words", [
    ("clips/Market.mov", "a clip is an .mp4"),
    ("Interactive script (HTML)/index.html", "one .zip"),
    ("Interactive script (HTML)/Second.zip", "Only one interactive script"),
    ("Videos/Overview.mp4", "go to the top"),
])
def test_a_file_out_of_place_is_refused(makers, sp, path, words):  # noqa: F811
    r = create(makers, files=FILES + [{"path": path, "size": 5}], preview="Walkthrough.mp4")
    assert r.status_code == 422 and words in r.json()["detail"]
    assert sp.created == []


@pytest.mark.parametrize("files, thumbnail", [
    (FILES, "Missing.jpg"), (FILES, "Talk_Track.docx"),
    ([{"path": "Big.png", "size": xdk.MAX_THUMBNAIL + 1}], "Big.png")])
def test_the_thumbnail_is_one_of_the_files_and_a_small_picture(makers, files, thumbnail):
    r = create(makers, files=files, thumbnail=thumbnail)
    assert r.status_code == 422 and "thumbnail" in r.json()["detail"]


def test_the_column_is_ticked_only_where_the_library_has_it(monkeypatch):
    wrote = []
    monkeypatch.setattr(uw.w, "write_fields", lambda c, t, item, fields: wrote.append((item, fields)))
    for has in (False, True):
        uw.mark_thumbnail(None, uw.Target(spec=ut.DEMO_CATALOG, site_id="s", drive_id="d", list_id="l",
                                          demo_content_type_id="c", product_note_field=None,
                                          has_thumbnail_flag=has), "I-1")
    assert wrote == [("I-1", {"HubThumbnail": True})]


# ─────────────────────────────────────────── the launch link and the demos

def test_the_link_and_demos_reach_the_kit_once_it_is_read(makers, sp, tmp_path):  # noqa: F811
    sync(tmp_path, "F-OTHER")
    r = create(makers, launch_url=XDP, for_demos=["demo-vdk"])
    assert r.status_code == 201, r.text
    record = r.json()
    upload_all(makers, sp, record)
    makers.post(f"/api/uploads/{record['id']}/finish", headers=MAKER)
    sync(tmp_path, record["folder_id"])
    kit = makers.get("/api/assets/demo-xdk", headers=MAKER).json()
    assert kit["launch_label"] == "Launch on XDP Hub"
    assert [d["asset_id"] for d in kit["for_demos"]] == ["demo-vdk"]
    demo = makers.get("/api/assets/demo-vdk", headers=MAKER).json()
    assert [k["asset_id"] for k in demo["xdks"]] == ["demo-xdk"]
    go = makers.get("/api/assets/demo-xdk/launch", headers=MAKER, follow_redirects=False)
    assert go.status_code == 302 and go.headers["location"] == XDP

    # Edited later, the new link is the only one kept.
    r = makers.put("/api/assets/demo-xdk/enablement", headers=BOSS,
                   json={"launch_url": None, "for_demos": []})
    assert r.status_code == 200
    assert "SECRET-TOKEN" not in (tmp_path / "owned" / "xdks.json").read_text(encoding="utf-8")
    assert makers.get("/api/assets/demo-xdk", headers=MAKER).json()["launch_label"] is None


def test_the_token_is_only_in_the_kits_file(makers, tmp_path):
    record = create(makers, launch_url=XDP).json()
    assert "SECRET-TOKEN" not in json.dumps(record)
    for who in (MAKER, BOSS):
        assert "SECRET-TOKEN" not in makers.get("/api/uploads", headers=who).text
    holding = [p.name for p in (tmp_path / "owned").rglob("*") if p.is_file()
               and "SECRET-TOKEN" in p.read_text(encoding="utf-8", errors="ignore")]
    assert holding == ["xdks.json"]
    sent = [e["detail"]["body"]["launch_url"] for e in admin_log._entries()
            if "launch_url" in (e.get("detail") or {}).get("body", {})]
    assert sent and all(u.endswith("?•••") for u in sent), "the Admin log has it without the token"


def test_a_cancelled_upload_keeps_no_link(makers, tmp_path):
    record = create(makers, launch_url=XDP).json()
    assert makers.post(f"/api/uploads/{record['id']}/cancel", headers=MAKER).status_code == 200
    assert "SECRET-TOKEN" not in (tmp_path / "owned" / "xdks.json").read_text(encoding="utf-8")


@pytest.mark.parametrize("body, words", [
    ({"launch_url": "http://xdp-hub.ptcxc.com/x"}, "https://"),
    ({"for_demos": ["no-such-demo"]}, "no demo with id")])
def test_a_bad_link_or_demo_is_refused_before_a_folder_is_made(makers, sp, body, words):  # noqa: F811
    r = create(makers, **body)
    assert r.status_code == 422 and words in r.json()["detail"]
    assert sp.created == []


def test_other_kinds_take_none_of_it(makers, sp):  # noqa: F811
    r = makers.post("/api/uploads", headers=MAKER, json={
        "target": "demo_catalog", "kind": "ldk", "values": KIT, "files": FILES[:2],
        "launch_url": XDP})
    assert r.status_code == 422 and "XDK only" in r.json()["detail"] and sp.created == []


# ─────────────────────────────────────────────────────────── who sees it

def test_whoever_can_create_one_sees_it_while_the_switch_is_off(makers, tmp_path):
    sync(tmp_path, "F-1")
    assert makers.get("/api/assets/demo-xdk", headers=MAKER).status_code == 200
    assert makers.get("/api/assets/demo-xdk", headers=ANN).status_code == 404
    access.create_group("GXC test", "", ["view_hub", access.Perm.VIEW_GXC.value, "access_internal"],
                        ["gxc@ptc.com"], "test")
    assert makers.get("/api/assets/demo-xdk",
                      headers=easyauth_headers("gxc@ptc.com")).status_code == 404, \
        "GXC waits for the switch, like every PTC employee"
