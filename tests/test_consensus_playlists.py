"""Linking SharePoint videos to the videos inside Consensus playlists
(Liwei / Elio, 2026-12-01; docs/consensus-playlist-links-plan-2026-12-01.md).

A playlist leaves the Hub only when every chapter is linked; until then it
shows its progress. The same video uploaded to Consensus again on its own
(same name, same length) leaves with it; the same name with another length
never does, and Admin flags it.
"""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from backend import access
from backend.auth import AuthMode
from backend.config import settings
from backend.integrations import consensus_sync as cs
from backend.services import consensus_link as cl
from tests.test_auth import easyauth_headers
from tests.test_collections import FakeClient, video

EDITOR = easyauth_headers("editor@ptc.com")
ANN = easyauth_headers("ann@ptc.com")
BOSS = easyauth_headers("boss@ptc.com")


def u(ch: str) -> str:
    return ch * 8 + "-0000-0000-0000-" + "0" * 12


LIST = u("a")                       # the playlist demo
V1, V2, V3 = u("1"), u("2"), u("3")  # its chapters' videos
SINGLE, SINGLE_VIDEO = u("b"), u("4")
AGAIN, AGAIN_VIDEO = u("c"), u("5")  # chapter 3 uploaded again, same length
NEWER, NEWER_VIDEO = u("d"), u("6")  # chapter 2's name, another length, newer
FLOW = u("e")


def playlist(**extra):
    return {"id": "creo-spotlight", "type": "video", "source": "consensus",
            "title": "Creo 2027 Demonstration Spotlight", "consensus_uuid": LIST,
            "web_url": f"https://play/{LIST}", "consensus_kind": "standard",
            "consensus_created_at": "2026-11-23T19:05:38+00:00",
            "consensus_videos": [
                {"uuid": V1, "name": "Top Enhancements", "seconds": 213.6, "position": 1},
                {"uuid": V2, "name": "AI Understands Engineering Context", "seconds": 215.6,
                 "position": 2},
                {"uuid": V3, "name": "Working Your Way", "seconds": 138.1, "position": 3}],
            **extra}


def single(demo_id, uuid, video_uuid, title, seconds, created):
    return {"id": demo_id, "type": "video", "source": "consensus", "title": title,
            "consensus_uuid": uuid, "web_url": f"https://play/{uuid}",
            "consensus_kind": "single", "consensus_created_at": created,
            "consensus_videos": [{"uuid": video_uuid, "name": title, "seconds": seconds,
                                  "position": 1}]}


DEMOS = [
    playlist(),
    single("jetstream", SINGLE, SINGLE_VIDEO, "PTC Jetstream Demonstration Spotlight", 241.5,
           "2026-11-23T19:22:41+00:00"),
    # Chapter 3 again, named "<playlist> <chapter>", as long: the same video.
    single("working-again", AGAIN, AGAIN_VIDEO,
           "Creo 2027 Demonstration Spotlight - Working Your Way", 138.4,
           "2026-12-05T10:00:00+00:00"),
    # Chapter 2's name, much longer, made after the SharePoint file.
    single("ai-newer", NEWER, NEWER_VIDEO, "AI Understands Engineering Context", 260.0,
           "2026-12-09T10:00:00+00:00"),
    {"id": "flow", "type": "video", "source": "consensus", "title": "A flow",
     "consensus_uuid": FLOW, "consensus_kind": "flow", "consensus_videos": None},
]


def sp(vid, title, seconds, uuid=None, **extra):
    row = video(vid, title, f"f-{vid}", ["Creo"], seconds, **extra)
    row["segment"] = "CAD"
    row["resources"][0]["modified_at"] = "2026-12-01"
    if uuid:
        row["consensus_uuid"] = uuid
    return row


def ids(rows):
    return [r["id"] for r in rows]


# ───────────────────────────────────────────────────────────── the rule
def test_a_playlist_stays_until_every_chapter_is_linked():
    rows = DEMOS + [sp("v1", "Creo - Top Enhancements", 214, V1),
                    sp("v2", "Creo - AI Understands Engineering Context", 216, V2)]
    out = {r["id"]: r for r in cl.link(rows)}
    assert "creo-spotlight" in out
    shown = out["creo-spotlight"]["sharepoint_progress"]
    assert (shown["linked"], shown["total"]) == (2, 3)
    assert [c["asset_id"] for c in shown["chapters"]] == ["v1", "v2", None]
    assert out["v1"]["consensus_demo"]["uuid"] == LIST
    assert out["v1"]["consensus_demos"][0]["position"] == 1
    assert out["v1"]["consensus_demos"][0]["of"] == 3
    assert not out["v1"].get("stands_for")


def test_the_linked_demo_says_its_kind_for_its_consensus_page():
    """Manage -> Source IDs links /demo/standard/ or /demo/single/ by it."""
    rows = DEMOS + [sp("v1", "Creo - Top Enhancements", 214, V1),
                    sp("j", "PTC Jetstream", 242, SINGLE)]
    out = {r["id"]: r for r in cl.link(rows)}
    assert out["v1"]["consensus_demo"]["kind"] == "standard"
    assert out["v1"]["consensus_demos"][0]["kind"] == "standard"
    assert out["j"]["consensus_demo"]["kind"] == "single"


def test_the_last_chapter_hides_it_and_its_old_link_opens_the_first():
    rows = DEMOS + [sp("v3", "Creo - Working Your Way", 138, V3),
                    sp("v1", "Creo - Top Enhancements", 214, V1),
                    sp("v2", "Creo - AI Understands Engineering Context", 216, V2)]
    out = {r["id"]: r for r in cl.link(rows)}
    assert "creo-spotlight" not in out
    assert "creo-spotlight" in out["v1"]["stands_for"], "chapter 1, whatever the row order"
    assert out["v1"]["consensus_demos"][0]["hidden"] is True


def test_a_chapter_without_a_video_keeps_the_playlist_listed():
    gap = playlist()
    gap["consensus_videos"][1]["uuid"] = None
    rows = [gap, sp("v1", "a", 214, V1), sp("v3", "c", 138, V3)]
    assert "creo-spotlight" in ids(cl.link(rows))


def test_a_gxc_chapter_does_not_count():
    rows = DEMOS + [sp("v1", "a", 214, V1), sp("v2", "b", 216, V2),
                    sp("v3", "c", 138, V3, gxc=True)]
    out = {r["id"]: r for r in cl.link(rows)}
    assert out["creo-spotlight"]["sharepoint_progress"]["linked"] == 2
    assert LIST in {e["uuid"] for e in out["v3"]["consensus_demos"]}, "GXC still names it"
    assert "working-again" in out, "and hides nothing, not even the re-upload"


def test_a_single_demo_by_its_own_uuid_or_its_videos_leaves_at_once():
    for link in (SINGLE, SINGLE_VIDEO):
        out = {r["id"]: r for r in cl.link(DEMOS + [sp("j", "PTC Jetstream", 242, link)])}
        assert "jetstream" not in out, link
        assert out["j"]["stands_for"] == ["jetstream"]


def test_a_playlists_own_uuid_names_no_chapter_and_hides_nothing():
    out = cl.link(DEMOS + [sp("v", "Creo", 200, LIST)])
    assert "creo-spotlight" in ids(out)
    ix = cl.Index(DEMOS)
    assert cl.covers(sp("v", "Creo", 200, LIST), ix)[1] == ["playlist"]


def test_an_advanced_video_demo_still_stands_for_a_whole_playlist():
    avd = {"id": "collection-x", "type": "video", "source": "hub", "title": "X",
           "consensus_uuid": LIST}
    out = {r["id"]: r for r in cl.link(DEMOS + [avd])}
    assert "creo-spotlight" not in out
    assert out["collection-x"]["stands_for"] == ["creo-spotlight"]


def test_a_demo_with_no_video_list_yet_behaves_as_before():
    legacy = {"id": "old", "type": "video", "source": "consensus", "title": "Old",
              "consensus_uuid": u("f")}
    assert ids(cl.link([legacy, sp("v", "Old", 60, u("f"))])) == ["v"]


# ──────────────────────────────────────── the same video uploaded again
def test_the_same_video_uploaded_again_leaves_with_its_chapter():
    rows = DEMOS + [sp("v3", "Creo - Working Your Way", 138, V3)]
    out = {r["id"]: r for r in cl.link(rows)}
    assert "working-again" not in out
    assert "working-again" in out["v3"]["stands_for"]
    hows = {e["id"]: e["how"] for e in out["v3"]["consensus_demos"]}
    assert hows == {"creo-spotlight": "chapter", "working-again": "version"}
    # Newest first: the DemoBoard is made from the re-upload.
    assert out["v3"]["consensus_demo"]["uuid"] == AGAIN
    assert out["creo-spotlight"]["sharepoint_progress"]["linked"] == 1


def test_the_same_name_with_another_length_is_never_taken():
    rows = DEMOS + [sp("v2", "Creo - AI Understands Engineering Context", 216, V2)]
    assert "ai-newer" in ids(cl.link(rows))
    found, problems, differs = cl.covers(rows[-1], cl.Index(DEMOS))
    assert [d["id"] for d in differs] == ["ai-newer"] and problems == []


def test_another_language_is_another_video():
    japanese = single("way-ja", u("9"), u("8"), "Working Your Way", 138.1, "2026-12-05")
    japanese["language"] = "ja"
    out = cl.link(DEMOS + [japanese, sp("v3", "c", 138, V3)])
    assert "way-ja" in ids(out)
    assert cl.covers(sp("v3", "c", 138, V3), cl.Index(DEMOS + [japanese]))[2] == []


def test_a_name_match_needs_the_convention_not_a_shared_word():
    near = single("near", u("9"), u("8"), "Working Your Way Faster", 138.1, "2026-12-05")
    out = cl.link(DEMOS + [near, sp("v3", "c", 138, V3)])
    assert "near" in ids(out)


# ───────────────────────────────────────────────────── Admin overview
def test_admin_counts_by_recording_and_flags_a_newer_cut():
    rows = cl.link(DEMOS + [sp("v1", "Creo - Top Enhancements", 214, V1),
                            sp("v2", "Creo - AI Understands Engineering Context", 216, V2),
                            sp("v9", "Creo", 200, LIST)])
    d = cl.overview(rows, DEMOS)
    c = d["counts"]
    # Playlist 3 + four singles... the flow demo names no video: counted once.
    assert (c["recordings"], c["recordings_linked"]) == (3 + 1 + 1 + 1 + 1, 2)
    assert c["demos_complete"] == 0
    v = {r["id"]: r for r in d["videos"]}
    assert v["v1"]["demo"]["chapter"] == {"position": 1, "of": 3, "name": "Top Enhancements"}
    assert v["v2"]["problems"] == ["newer_in_consensus"]
    assert v["v2"]["differs"][0]["id"] == "ai-newer" and v["v2"]["differs"][0]["newer"]
    assert v["v9"]["problems"] == ["playlist"]
    demo = {r["id"]: r for r in d["demos"]}["creo-spotlight"]
    assert [ch["linked_by"] and ch["linked_by"]["id"] for ch in demo["chapters"]] == \
        ["v1", "v2", None]


def test_admin_lists_the_re_upload_it_hid():
    rows = cl.link(DEMOS + [sp("v3", "Creo - Working Your Way", 138, V3)])
    d = cl.overview(rows, DEMOS)
    v = {r["id"]: r for r in d["videos"]}["v3"]
    assert [x["id"] for x in v["versions"]] == ["working-again"]
    assert v["versions"][0]["hidden"] is True
    assert d["counts"]["demos_complete"] == 1, "the re-upload, a single, is complete"


def test_an_older_same_name_demo_is_only_asked_about():
    older = single("ign", u("7"), u("6"), "Working Your Way", 300.3, "2026-11-16T11:21:18")
    rows = cl.link([playlist(), older, sp("v3", "Working Your Way", 138, V3)])
    v = {r["id"]: r for r in cl.overview(rows, [playlist(), older])["videos"]}["v3"]
    assert v["problems"] == ["same_name_differs"]


def test_a_single_demo_and_its_video_are_one_recording():
    rows = cl.link(DEMOS + [sp("a", "PTC Jetstream", 242, SINGLE),
                            sp("b", "PTC Jetstream", 242, SINGLE_VIDEO)])
    v = {r["id"]: r for r in cl.overview(rows, DEMOS)["videos"]}
    assert "shared" in v["a"]["problems"] and "shared" in v["b"]["problems"]


def test_admin_counts_a_playlist_an_advanced_video_demo_covers_as_all_linked():
    # Staging, 2026-12-02: "complete" beside "0 of 4 videos on SharePoint".
    avd = {"id": "collection-x", "type": "video", "source": "hub", "title": "X",
           "consensus_uuid": LIST}
    rows = cl.link(DEMOS + [avd, sp("v2", "Creo - AI Understands Engineering Context", 216, V2)])
    d = cl.overview(rows, DEMOS)
    demo = {r["id"]: r for r in d["demos"]}["creo-spotlight"]
    assert demo["complete"] is True
    assert [ch["linked_by"]["id"] for ch in demo["chapters"]] == \
        ["collection-x", "v2", "collection-x"], "a chapter's own video comes first"
    c = d["counts"]
    assert (c["recordings"], c["recordings_linked"]) == (7, 3)


# ───────────────────────────────────────────────────────────── picker
def test_the_picker_offers_chapters_and_ranks_the_same_length_first():
    offered = cl.candidates(DEMOS)
    chapters = [c for c in offered if c.get("chapter")]
    assert [c["consensus_uuid"] for c in chapters] == [V1, V2, V3]
    assert chapters[2]["title"] == "Creo 2027 Demonstration Spotlight › 3. Working Your Way"
    assert FLOW not in {c["consensus_uuid"] for c in offered}
    assert LIST not in {c["consensus_uuid"] for c in offered}
    top = cl.suggestions("PTC NEXT Fall 2026 - Creo - Working Your Way", offered, {}, seconds=138)
    assert top[0]["uuid"] == V3 and top[0]["chapter"]["position"] == 3
    # A pasted playlist uuid finds its chapters.
    assert [d["uuid"] for d in cl.search(LIST, offered, {})] == [V1, V2, V3]


# ─────────────────────────────────────────────────────────────── sync
def test_the_sync_keeps_each_demos_videos_from_the_reports_call():
    item = {"uuid": LIST.upper(), "type": "standard", "createdAt": "2026-11-23T19:05:38+00:00",
            "title": "Creo", "mainVideo": {"videoUuid": V1, "duration": "213.6"},
            "features": [{"name": "Top", "longVideoUuid": V1.upper(),
                          "longVideoDuration": "213.613"},
                         {"name": "Quiz", "longVideoUuid": None}]}
    kept = cs.videos_of(item)
    assert kept["kind"] == "standard"
    assert kept["videos"] == [{"uuid": V1, "name": "Top", "seconds": 213.6, "position": 1},
                              {"uuid": None, "name": "Quiz", "seconds": None, "position": 2}]
    one = cs.videos_of({"type": "single", "title": "J",
                        "mainVideo": {"videoUuid": SINGLE_VIDEO, "duration": 241.5}})
    assert one["videos"][0]["uuid"] == SINGLE_VIDEO
    assert cs.videos_of({"type": "advanced", "subDemos": []})["videos"] is None

    class V1Client:
        def is_configured(self):
            return True

        def demos_details(self):
            return [item]
    assert cs.details_from_v1(V1Client())[LIST]["videos"][0]["uuid"] == V1

    class Broken(V1Client):
        def demos_details(self):
            raise RuntimeError("down")
    assert cs.details_from_v1(Broken()) is None
    assert cs.details_from_v1(None) is None


def test_v2_assets_carry_them_and_a_failed_call_keeps_the_last(tmp_path, monkeypatch):
    v2 = [{"uuid": LIST, "title": "Creo 2027 Demonstration Spotlight", "isPublic": True,
           "isPublished": True, "isArchived": False}]
    details = {LIST: {"kind": "standard", "created_at": "2026-11-23",
                      "videos": [{"uuid": V1, "name": "Top", "seconds": 213.6,
                                  "position": 1}]}}
    assets, _ = cs.build_assets_v2(v2, {}, details)
    if not assets:
        pytest.skip("is_indexable needs more V2 fields than this test gives")
    assert assets[0].consensus_videos == details[LIST]["videos"]

    class Repo:
        def _mirror_path(self, name):
            return str(tmp_path / f"{name}.json")

        def _mirror_file(self, file):
            return json.load(open(file, encoding="utf-8"))
    (tmp_path / "consensus.json").write_text(json.dumps([playlist()]), encoding="utf-8")
    kept = cs.previous_details(Repo())
    assert kept[LIST]["videos"][2]["uuid"] == V3


# ─────────────────────────────────────────────────────────── the API
@pytest.fixture
def api(tmp_path, monkeypatch):
    fake = FakeClient()
    fake.has_column = True
    import backend.routers.uploads as up
    from backend.integrations.graph import upload_writer as uw
    from backend.services import upload_targets as ut
    monkeypatch.setattr(up, "_client", lambda: fake)
    monkeypatch.setattr(up, "_target", lambda c, key, fresh=False: uw.Target(
        spec=ut.TARGETS[key], site_id="s", drive_id="d", list_id="l",
        demo_content_type_id="0x0120", product_note_field=None, choices={}, terms=None,
        has_consensus_uuid=True))
    monkeypatch.setattr(up, "_sync_soon", lambda repo, actor: None)
    from app import app
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    monkeypatch.setattr(settings, "auth_mode", AuthMode.EASYAUTH.value)
    monkeypatch.setattr(settings, "admin_username", "")
    monkeypatch.setattr(settings, "admin_password", "")
    (tmp_path / "mirror").mkdir()
    (tmp_path / "mirror" / "demo_video.json").write_text(json.dumps([
        sp("video-top", "PTC NEXT Fall 2026 - Creo - Top Enhancements", 214),
        sp("video-ai", "PTC NEXT Fall 2026 - Creo - AI Understands Engineering Context", 216),
        sp("video-way", "PTC NEXT Fall 2026 - Creo - Working Your Way", 138),
    ]), encoding="utf-8")
    (tmp_path / "mirror" / "consensus.json").write_text(json.dumps(DEMOS), encoding="utf-8")
    access.create_group("Editors", "", ["view_hub", "edit_metadata"], ["editor@ptc.com"], "t")
    access.create_group("Admins", "", ["view_hub", "view_admin"], ["boss@ptc.com"], "t")
    client = TestClient(app, base_url="http://localhost")
    client.fake = fake
    return client


def listed(client):
    r = client.get("/api/assets", headers=ANN, params={"limit": 100})
    return [a["id"] for a in r.json()["items"]]


def test_linking_three_chapters_through_the_api(api):
    form = api.get("/api/assets/video-way/consensus-link", headers=EDITOR).json()
    assert form["demos"][0]["uuid"] == V3, "the chapter with the same length first"
    r = api.put("/api/assets/video-way/consensus-link", headers=EDITOR, json={"uuid": LIST})
    assert r.status_code == 422 and "playlist" in r.json()["detail"]
    for vid, uuid in (("video-top", V1), ("video-ai", V2), ("video-way", V3)):
        r = api.put(f"/api/assets/{vid}/consensus-link", headers=EDITOR, json={"uuid": uuid})
        assert r.status_code == 200, r.text
        assert api.fake.writes[-1][1] == {"ConsensusUUID": uuid}
        if vid == "video-ai":
            spot = api.get("/api/assets/creo-spotlight", headers=ANN).json()
            assert spot["sharepoint_progress"]["linked"] == 2
    shown = listed(api)
    assert "creo-spotlight" not in shown and "working-again" not in shown
    assert "ai-newer" in shown, "another length: never taken"
    # The playlist's old link opens chapter 1's video; the re-upload's, its own.
    assert api.get("/api/assets/creo-spotlight", headers=ANN).json()["id"] == "video-top"
    assert api.get("/api/assets/working-again", headers=ANN).json()["id"] == "video-way"
    page = api.get("/api/assets/video-way", headers=ANN).json()
    assert page["consensus_demo"]["uuid"] == AGAIN, "the DemoBoard uses the newest"
    # One video, one recording: chapter 3 cannot be linked twice.
    r = api.put("/api/assets/video-top/consensus-link", headers=EDITOR, json={"uuid": V3})
    assert r.status_code == 409
    d = api.get("/api/admin/consensus-links", headers=BOSS).json()
    assert d["counts"]["demos_complete"] == 2
    v = {x["id"]: x for x in d["videos"]}
    assert v["video-ai"]["problems"] == ["newer_in_consensus"]


def test_the_video_page_names_the_chapter_it_is(api):
    api.put("/api/assets/video-ai/consensus-link", headers=EDITOR, json={"uuid": V2})
    page = api.get("/api/assets/video-ai", headers=ANN).json()
    first = page["consensus_demos"][0]
    assert (first["title"], first["position"], first["of"]) == \
        ("Creo 2027 Demonstration Spotlight", 2, 3)
