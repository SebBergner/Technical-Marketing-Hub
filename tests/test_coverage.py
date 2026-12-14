"""Dashboard -> Coverage: capability areas and releases (Elio, 2026-12-11)."""
from __future__ import annotations

import json
from datetime import date

import pytest
from fastapi.testclient import TestClient

from backend import access
from backend.auth import AuthMode
from backend.config import settings
from backend.services import coverage as cv
from tests.test_auth import easyauth_headers

TAGGER = easyauth_headers("pm@ptc.com")            # Tag capability areas and releases
STAFF = easyauth_headers("someone@ptc.com")        # PTC employee: View Hub activity
READER = easyauth_headers("boss@ptc.com")           # View Admin: may read Coverage, no GXC
OPS = easyauth_headers("ops@ptc.com")              # Run sync & migration
PARTNER = easyauth_headers("p@partner.it")

TODAY = date(2026, 12, 14)
CFG = cv.config("Creo")


def demo(**kw):
    base = {"id": "d", "type": "video", "source": "sharepoint", "title": "A demo",
            "products": ["Creo Parametric"], "uploaded_at": "2025-01-10"}
    base.update(kw)
    return base


# ─────────────────────────────────────────────────────────────── releases
@pytest.mark.parametrize("text,release", [
    ("7.0", "Creo 7.0"), ("Creo 8.0", "Creo 8.0"), ("6.0.1.0", "Creo 6.0"),
    ("10.0.0.1-001", "Creo 10.0"), ("13.4", "Creo 13.0"), ("2027", "Creo 2027"),
    ("Creo 7.0 & Creo 5.0", "Creo 7.0"), ("2.0", "Creo 3.0 or earlier"),
    ("NA", None), ("", None), (None, None), ("99", None),
])
def test_product_version_as_sharepoint_holds_it(text, release):
    assert cv.version_release(text, CFG) == release


@pytest.mark.parametrize("title,release", [
    ("Creo 13 Teaser", "Creo 13.0"), ("What's New in Creo Parametric 11.0", "Creo 11.0"),
    ("Creo 2027 Highlights", "Creo 2027"), ("Explore What's New in Mathcad Prime 10.0", None),
    ("Creo+ Real-Time Collaboration", None),
])
def test_a_version_named_in_the_title(title, release):
    assert cv.title_release(title, CFG) == release


def test_by_date_with_the_launch_window():
    mid = cv.date_release(date(2025, 1, 10), CFG)
    assert mid[:2] == ("Creo 11.0", "Medium")
    before = cv.date_release(date(2026, 6, 6), CFG)          # four days before Creo 13
    assert before[:2] == ("Creo 13.0", "Low") and "likely launch content" in before[2]
    after = cv.date_release(date(2025, 6, 20), CFG)          # sixteen days after Creo 12
    assert after[:2] == ("Creo 12.0", "Low")
    assert cv.date_release(date(2015, 1, 1), CFG)[0] == "Creo 3.0 or earlier"
    assert cv.date_release(None, CFG)[0] is None
    # Creo 2027: planned GA 2026-11-04 (launch gate, via PTC Copilot 2026-12-14).
    assert cv.date_release(date(2026, 12, 13), CFG)[0] == "Creo 2027"
    assert cv.date_release(date(2026, 10, 1), CFG)[:2] == ("Creo 2027", "Low")
    assert cv.date_release(date(2026, 8, 20), CFG)[:2] == ("Creo 13.0", "Medium")
    no_date = {**CFG, "releases": CFG["releases"][:-1] + [
        {**CFG["releases"][-1], "ga": None}]}
    assert cv.date_release(date(2026, 12, 13), no_date)[0] == "Creo 13.0", \
        "a release with no launch date is never credited by date"


def test_products_with_releases_of_their_own_are_not_on_creos_train():
    assert not cv.versioned(["Mathcad Prime"], CFG)
    assert not cv.versioned(["Creo Illustrate", "Creo View"], CFG)
    assert cv.versioned(["Mathcad", "Creo Parametric"], CFG)
    assert cv.versioned([], CFG)


def test_which_evidence_wins_for_the_release():
    kit = demo(type="ldk", product_version="7.0", title="Creo 11 kit", uploaded_at="2019-11-02")
    assert cv.release_of(kit, CFG)["release"] == "Creo 7.0"
    assert cv.release_of({**kit, "product_version": None}, CFG)["basis"] == "title"
    assert cv.release_of({**kit, "product_version": None, "title": "Kit"}, CFG)["basis"] == "date"
    mathcad = {**kit, "products": ["Mathcad Prime"]}
    assert cv.release_of(mathcad, CFG)["release"] == cv.NOT_VERSIONED, \
        "its Product Version is Mathcad's"
    tagged = cv.release_of(mathcad, CFG, {"release": "Creo 12.0", "by": "pm@ptc.com"})
    assert tagged == {"release": "Creo 12.0", "basis": "hub", "confidence": "High",
                      "why": "Set on the Hub by pm@ptc.com"}


# ────────────────────────────────────────────────────────── capability areas
def test_which_evidence_wins_for_the_areas():
    sim = demo(products=["Creo Parametric", "Creo Simulation Live"], title="Overview")
    assert cv.areas_of(sim, CFG)["areas"] == ["Simulation & Analysis"]
    assert cv.areas_of(sim, CFG)["basis"] == "products"
    worded = demo(title="Sheet Metal Design in Creo")
    assert cv.areas_of(worded, CFG)["areas"] == ["Sheet Metal & Weld Design"]
    assert cv.areas_of(worded, CFG)["basis"] == "title"
    ai = {"areas": ["Mold, Tooling & Die Design", "Not an area"], "confidence": "Low", "reason": "r"}
    out = cv.areas_of(worded, CFG, suggestion=ai)
    assert out["areas"] == ["Mold, Tooling & Die Design"] and out["basis"] == "ai", \
        "an AI suggestion beats title words; unknown areas are dropped"
    assert cv.areas_of(sim, CFG, suggestion=ai)["basis"] == "products", "products beat AI"
    hub = cv.areas_of(sim, CFG, {"areas": []}, ai)
    assert hub["areas"] == [] and hub["reviewed"] and hub["basis"] == "hub", \
        "a reviewer may say: no area"
    assert not cv.areas_of(sim, CFG)["reviewed"]
    assert cv.areas_of(demo(title="Bobcat walkthrough"), CFG)["basis"] == "none"


def test_title_words_match_whole_words_only():
    assert cv.areas_of(demo(title="Remolding the bracket"), CFG)["areas"] == []
    assert cv.areas_of(demo(title="Creo AI Assist"), CFG)["areas"] == ["AI-Assisted Design"]


# ─────────────────────────────────────────────────────────────── freshness
def test_videos_by_age_kits_by_releases_behind():
    assert cv.freshness(demo(uploaded_at="2026-03-01"), "Creo 12.0", CFG, TODAY)["status"] == "Fresh"
    assert cv.freshness(demo(uploaded_at="2025-03-01"), "Creo 11.0", CFG, TODAY)["status"] == "Aging"
    assert cv.freshness(demo(uploaded_at="2022-03-01"), "Creo 8.0", CFG, TODAY)["status"] == "Stale"
    kit = demo(type="vdk", uploaded_at="2019-11-02")       # a file date: not used
    assert cv.freshness(kit, "Creo 13.0", CFG, TODAY)["status"] == "Fresh"     # 1 behind
    assert cv.freshness(kit, "Creo 12.0", CFG, TODAY)["status"] == "Aging"     # 2 behind
    assert cv.freshness(kit, "Creo 10.0", CFG, TODAY)["status"] == "Aging"     # 4: in support
    assert cv.freshness(kit, "Creo 9.0", CFG, TODAY)["status"] == "Stale"      # past support
    assert cv.freshness(kit, "Creo 2027", CFG, TODAY)["behind"] == 0
    assert cv.freshness(kit, cv.NOT_VERSIONED, CFG, TODAY)["status"] == "Not rated"
    confirmed = {**kit, "still_current_until": "2027-06-01"}
    assert cv.freshness(confirmed, "Creo 5.0", CFG, TODAY)["status"] == "Fresh"
    lapsed = {**kit, "still_current_until": "2026-06-01"}
    assert cv.freshness(lapsed, "Creo 5.0", CFG, TODAY)["status"] == "Stale"


def test_releases_behind():
    assert cv.releases_behind("Creo 2027", CFG, TODAY) == 0
    assert cv.releases_behind("Creo 13.0", CFG, TODAY) == 1
    assert cv.releases_behind("Creo 4.0", CFG, TODAY) == 10
    assert cv.releases_behind("Creo 3.0 or earlier", CFG, TODAY) == 11
    assert cv.releases_behind(None, CFG, TODAY) is None


# ─────────────────────────────────────────────────────────────── settings
def test_the_cad_segment_is_creo_and_mathcad():
    """Elio, 2026-12-14: Creo Illustrate and Creo View are not counted;
    a demo that also shows Creo is; one that adds only other umbrellas'
    products (Windchill, Arbortext) is not."""
    assert cv.excluded(["Creo Illustrate"], CFG)
    assert cv.excluded(["Creo Illustrate", "Windchill"], CFG)
    assert cv.excluded(["Arbortext Editor", "Creo Illustrate", "Windchill PDMLink"], CFG)
    assert cv.excluded(["Creo View", "Creo Illustrate"], CFG)
    assert not cv.excluded(["Creo Illustrate", "Creo Parametric"], CFG)
    assert not cv.excluded(["Mathcad Prime"], CFG)
    assert not cv.excluded([], CFG)
    names = [a["name"] for a in CFG["areas"]]
    assert "Engineering Calculations (Mathcad)" in names and "Creo Illustrate" not in names and "Creo View" not in names


def test_settings_replace_whole_keys_and_null_restores(data_dir_in_tmp):
    out = cv.save_config("Creo", {"launch_window_days": 30}, "ops")
    assert out["launch_window_days"] == 30 and out["customised"] == ["launch_window_days"]
    assert cv.config("creo")["launch_window_days"] == 30
    assert cv.save_config("Creo", {"launch_window_days": None}, "ops")["launch_window_days"] == 45


def test_settings_the_counting_cannot_use_are_refused(data_dir_in_tmp):
    with pytest.raises(cv.CoverageError, match="order"):
        cv.save_config("Creo", {"releases": [{"name": "B", "ga": "2020-01-01"},
                                              {"name": "A", "ga": "2019-01-01"}]}, "ops")
    with pytest.raises(cv.CoverageError, match="excluded_products"):
        cv.save_config("Creo", {"excluded_products": "Creo View"}, "ops")
    with pytest.raises(cv.CoverageError, match="Unknown"):
        cv.save_config("Creo", {"colour": "red"}, "ops")
    with pytest.raises(cv.CoverageError, match="No coverage"):
        cv.config("Onshape")


# ─────────────────────────────────────────────────────────────── the routes
KIT = {"id": "aax-kit", "type": "ldk", "source": "sharepoint", "title": "Advanced Assembly Kit",
       "products": ["Creo Parametric", "Creo AAX"], "segment": "CAD", "source_item_id": "f1",
       "product_version": "11.0", "uploaded_at": "2024-03-25"}
VIDEO = {"id": "creo-13-teaser", "type": "video", "source": "consensus",
         "title": "Creo 13 Teaser", "consensus_uuid": "u-13", "products": ["Creo"],
         "segment": "CAD", "uploaded_at": "2026-06-06", "tags": []}
MATHCAD = {"id": "mathcad-kit", "type": "vdk", "source": "sharepoint", "title": "Mathcad Kit",
           "products": ["Mathcad Prime"], "segment": "CAD", "source_item_id": "f2",
           "product_version": "10.0", "uploaded_at": "2024-03-25"}
WINDCHILL = {"id": "wc-kit", "type": "ldk", "source": "sharepoint", "title": "Windchill Kit",
             "products": ["Windchill"], "segment": "PLM", "source_item_id": "f3"}
ILLUSTRATE = {"id": "illustrate-kit", "type": "vdk", "source": "sharepoint",
              "title": "Creo Illustrate Kit", "products": ["Creo Illustrate"], "segment": "CAD",
              "source_item_id": "f5", "uploaded_at": "2025-03-25"}
GXC = {"id": "gxc-creo-sim", "type": "video", "source": "sharepoint",
       "title": "Creo Simulation Live for GXC", "products": ["Creo Simulation Live"],
       "segment": "CAD", "source_item_id": "f4", "uploaded_at": "2026-01-05"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    from app import app
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    monkeypatch.setattr(settings, "auth_mode", AuthMode.EASYAUTH.value)
    monkeypatch.setattr(settings, "admin_username", "")
    monkeypatch.setattr(settings, "admin_password", "")
    (tmp_path / "mirror").mkdir()
    (tmp_path / "owned").mkdir(exist_ok=True)
    (tmp_path / "mirror" / "sharepoint.json").write_text(
        json.dumps([KIT, MATHCAD, WINDCHILL, ILLUSTRATE]), encoding="utf-8")
    (tmp_path / "mirror" / "consensus.json").write_text(json.dumps([VIDEO]), encoding="utf-8")
    (tmp_path / "mirror" / "gxc_video.json").write_text(json.dumps([GXC]), encoding="utf-8")
    # Coverage needs View Admin on every call until Elio approves it (2026-12-14).
    access.create_group("PMs", "", ["view_hub", "view_reports", "view_admin", "tag_coverage"],
                        ["pm@ptc.com"], "t")
    access.create_group("Ops", "", ["view_hub", "view_reports", "view_admin", "run_sync"],
                        ["ops@ptc.com"], "t")
    access.create_group("Readers", "", ["view_hub", "view_reports", "view_admin"],
                        ["boss@ptc.com"], "t")
    c = TestClient(app, base_url="http://localhost")
    c.tmp = tmp_path
    return c


def test_before_the_first_snapshot_the_tab_says_so(client):
    d = client.get("/api/coverage", headers=READER).json()
    assert d["snapshot"] is None and d["products"] == ["Creo"]
    assert d["can_tag"] is False and d["can_configure"] is False


def test_only_administrators_see_coverage_until_it_is_approved(client):
    """Liwei, 2026-12-14: View Admin on every call, its own permission too."""
    assert client.get("/api/coverage", headers=STAFF).status_code == 403
    assert client.get("/api/coverage/settings", headers=STAFF).status_code == 403
    access.create_group("Taggers", "", ["view_hub", "view_reports", "tag_coverage"],
                        ["tagger@ptc.com"], "t")
    tagger = easyauth_headers("tagger@ptc.com")
    assert client.post("/api/coverage/refresh", headers=tagger).status_code == 403
    assert client.put("/api/coverage/tags/aax-kit", json={"areas": []},
                      headers=tagger).status_code == 403
    assert client.post("/api/coverage/refresh", headers=READER).status_code == 403, \
        "View Admin alone does not tag"


def test_partners_and_strangers_see_nothing(client):
    assert client.get("/api/coverage", headers=PARTNER).status_code == 403
    assert client.get("/api/coverage").status_code == 401
    assert client.get("/api/coverage/review", headers=STAFF).status_code == 403
    assert client.post("/api/coverage/refresh", headers=STAFF).status_code == 403
    assert client.put("/api/coverage/tags/aax-kit", json={"areas": []},
                      headers=STAFF).status_code == 403
    assert client.put("/api/coverage/settings", json={}, headers=TAGGER).status_code == 403


def test_a_snapshot_counts_the_products_demos(client):
    r = client.post("/api/coverage/refresh", headers=TAGGER)
    assert r.status_code == 200, r.text
    assert r.json()["demos"] == 4, \
        "Creo kit, Creo video, Mathcad kit, GXC video; not Windchill, not Creo Illustrate"
    d = client.get("/api/coverage", headers=TAGGER).json()
    assert d["can_tag"] and d["history"] == [date.today().isoformat()]
    rows = {r["id"]: r for r in d["snapshot"]["rows"]}
    assert rows["aax-kit"]["areas"] == ["Assembly Design & Mechanisms"]
    assert rows["aax-kit"]["release"] == "Creo 11.0"
    assert rows["creo-13-teaser"]["release"] == "Creo 13.0"
    assert rows["creo-13-teaser"]["library"] == "Consensus"
    assert rows["mathcad-kit"]["release"] == "n/a"
    assert rows["mathcad-kit"]["areas"] == ["Engineering Calculations (Mathcad)"]
    assert "suggestion" not in rows["aax-kit"], "suggestions stay in the review list"


def test_a_reader_without_gxc_access_gets_no_gxc_rows(client):
    client.post("/api/coverage/refresh", headers=TAGGER)
    seen = {r["id"] for r in client.get("/api/coverage", headers=READER).json()["snapshot"]["rows"]}
    assert "gxc-creo-sim" not in seen and "aax-kit" in seen


def test_tagging_counts_at_once_in_review_and_after_a_refresh(client):
    r = client.put("/api/coverage/tags/creo-13-teaser",
                   json={"areas": ["Product Launch"], "release": "Creo 13.0"}, headers=TAGGER)
    assert r.status_code == 200, r.text
    assert r.json()["areas"] == ["Product Launch"] and r.json()["reviewed"]
    store = json.loads((client.tmp / "owned" / "coverage_tags.json").read_text("utf-8"))
    assert set(store) == {"consensus:u-13"}, "a Consensus demo by its uuid"
    assert store["consensus:u-13"]["by"] == "user:pm@ptc.com"
    review = {r["id"]: r for r in client.get("/api/coverage/review", headers=TAGGER).json()["rows"]}
    assert review["creo-13-teaser"]["areas_basis"] == "hub"
    # Null sends a field back to automatic; the entry goes once both are.
    client.put("/api/coverage/tags/creo-13-teaser", json={"areas": None, "release": None},
               headers=TAGGER)
    assert json.loads((client.tmp / "owned" / "coverage_tags.json").read_text("utf-8")) == {}


def test_tags_outside_the_lists_are_refused(client):
    bad = client.put("/api/coverage/tags/aax-kit", json={"areas": ["Teleportation"]},
                     headers=TAGGER)
    assert bad.status_code == 400 and "Teleportation" in bad.json()["detail"]
    assert client.put("/api/coverage/tags/aax-kit", json={"release": "Creo 99"},
                      headers=TAGGER).status_code == 400
    assert client.put("/api/coverage/tags/wc-kit", json={"areas": []},
                      headers=TAGGER).status_code == 404, "not a Creo demo"


def test_ai_suggestions_are_imported_for_listed_demos_only(client):
    r = client.post("/api/coverage/suggestions", headers=OPS, json={
        "source": "test", "items": {
            "creo-13-teaser": {"areas": ["Product Launch", "Nope"], "confidence": "High",
                               "reason": "Teaser for Creo 13"},
            "no-such-demo": {"areas": ["Simulation & Analysis"]}}})
    assert r.status_code == 200, r.text
    assert r.json() == {"kept": 1, "unknown_ids": ["no-such-demo"], "unknown_areas": ["Nope"]}
    review = {r["id"]: r for r in client.get("/api/coverage/review", headers=TAGGER).json()["rows"]}
    teaser = review["creo-13-teaser"]
    assert teaser["areas_basis"] == "ai" and teaser["areas"] == ["Product Launch"]
    assert teaser["suggestion"]["reason"] == "Teaser for Creo 13"


def test_settings_by_whoever_runs_the_syncs(client):
    r = client.put("/api/coverage/settings", json={"launch_window_days": 0}, headers=OPS)
    assert r.status_code == 200 and r.json()["launch_window_days"] == 0
    assert client.get("/api/coverage/settings", headers=READER).json()["launch_window_days"] == 0


def test_writes_are_in_the_admin_log(client):
    from backend import admin_log
    client.put("/api/coverage/tags/aax-kit", json={"areas": ["Core Part Modeling"]}, headers=TAGGER)
    entries = admin_log.read(limit=50)["items"]
    tagged = [e for e in entries if e.get("path") == "/api/coverage/tags/aax-kit"]
    assert tagged and tagged[0]["category"] == "Coverage"
    assert tagged[0]["action"] == "Tagged a demo's capability areas or release"


# ─────────────────────────────────────────────────────────────── the month
def test_one_snapshot_a_month(data_dir_in_tmp):
    class Repo:
        def list(self, query):
            return type("Page", (), {"items": [demo(id="a", title="Creo 12 Teaser")]})()
    assert cv.tick(Repo(), date(2026, 12, 14)) == ["Creo"]
    assert cv.tick(Repo(), date(2026, 12, 31)) == [], "December has one"
    assert cv.tick(Repo(), date(2027, 1, 1)) == ["Creo"]
    assert cv.history("Creo") == ["2027-01-01", "2026-12-14"]
    assert cv.load_snapshot("Creo")["as_of"] == "2027-01-01"
    assert cv.load_snapshot("Creo", "2026-12-14")["rows"][0]["release"] == "Creo 12.0"
    assert cv.next_due(date(2026, 12, 14)) == "2027-01-01"


def test_tagging_is_a_new_permission_for_the_team_never_partners():
    assert access.Perm.TAG_COVERAGE.value in access.INTRODUCED_FOR
    assert access.Perm.TAG_COVERAGE.value in access.PARTNER_NEVER
