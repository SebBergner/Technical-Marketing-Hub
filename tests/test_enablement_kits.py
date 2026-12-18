"""Enablement Kits (2026-12-18): services/enablement_kits.py.

PTC staff only, behind an Admin switch (administrators preview while it is
off), linked to the demos they are for, with a launch link that is counted
and never shown to anyone who cannot change it."""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from backend import admin_log
from backend.auth import AuthMode
from backend.config import settings
from backend.repositories.base import AssetQuery
from backend.repositories.json_repo import JsonAssetRepository
from backend.services import enablement_kits as ek
from backend.services import sharepoint_mapping as m
from tests.test_auth import easyauth_headers

ADMIN, STAFF, PARTNER = "boss@ptc.com", "someone@ptc.com", "p@partner.it"
XDP = "https://xdp-hub.ptcxc.com/launch/bobcat-industrial-interactive-app?s=SECRET-TOKEN"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    (tmp_path / "mirror").mkdir()
    rows = [{"id": "bobcat-ipl", "type": "vdk", "title": "Bobcat IPL", "products": ["Creo"],
             "segment": "PLM", "source_item_id": "F-IPL", "customer_facing": True,
             "resources": [{"name": "Bobcat.mp4", "kind": "video", "item_id": "I-1"}]},
            {"id": "bobcat-xdp", "type": "enablement_kit", "title": "Bobcat XDP",
             "products": ["Creo"], "segment": "PLM", "source_item_id": "F-XDP",
             "customer_facing": True,
             "resources": [{"name": "Market_1.1.mp4", "kind": "video", "subfolder": "clips",
                            "item_id": "I-2"}]},
            {"id": "hill", "type": "vdk", "title": "Hill Helicopters", "products": ["Creo"],
             "segment": "PLM", "source_item_id": "F-HILL"}]
    (tmp_path / "mirror" / "sharepoint.json").write_text(json.dumps(rows), encoding="utf-8")
    return JsonAssetRepository(str(tmp_path))


@pytest.fixture
def client(repo, monkeypatch):
    from app import app
    monkeypatch.setattr(settings, "auth_mode", AuthMode.EASYAUTH.value)
    monkeypatch.setattr(settings, "admin_username", "")
    monkeypatch.setattr(settings, "admin_password", "")
    monkeypatch.setattr(settings, "hub_admin_emails", ADMIN)
    yield TestClient(app, base_url="http://localhost")
    app.dependency_overrides.clear()


def get(client, who, url, **kw):
    return client.get(url, headers=easyauth_headers(who), **kw)


def switch_on(repo):
    repo.set_hub_settings("user:" + ADMIN, **{ek.SWITCH: True})


def listed(client, who):
    return [a["id"] for a in get(client, who, "/api/assets?page_size=50").json()["items"]]


# ─────────────────────────────────────────────────────────── mapping

def test_the_demo_type_maps_and_stays_out_of_the_video_libraries():
    assert m.TYPE_MAP["Enablement Kit"] == ek.KIT_TYPE
    assert ek.KIT_TYPE in m.FOLDER_ONLY_TYPES


def test_a_kit_is_always_ptc_only_and_never_customer_facing(repo):
    kit = repo.get("bobcat-xdp")
    assert kit.internal and kit.customer_facing is False
    assert repo.get("bobcat-ipl").internal is False


# ─────────────────────────────────────────────────────────── who sees it

def test_switched_off_only_administrators_see_kits(client):
    assert "bobcat-xdp" in listed(client, ADMIN)
    assert "bobcat-xdp" not in listed(client, STAFF)
    assert get(client, STAFF, "/api/assets/bobcat-xdp").status_code == 404


def test_switched_on_ptc_staff_see_kits_and_partners_never(client, repo):
    switch_on(repo)
    assert "bobcat-xdp" in listed(client, STAFF)
    assert get(client, STAFF, "/api/assets/bobcat-xdp").status_code == 200
    assert "bobcat-xdp" not in listed(client, PARTNER)
    for url in ("/api/assets/bobcat-xdp", "/api/assets/bobcat-xdp/launch",
                "/api/assets/bobcat-xdp/related"):
        assert get(client, PARTNER, url, follow_redirects=False).status_code == 404, url
    hits = get(client, PARTNER, "/api/assets?q=Bobcat").json()["items"]
    assert [a["id"] for a in hits] == ["bobcat-ipl"]
    types = [f["value"] for f in get(client, PARTNER, "/api/taxonomy").json()["types"]]
    assert ek.KIT_TYPE not in types


def test_the_type_facet_appears_only_for_whoever_may_see_kits(client, repo):
    def types(who):
        return [f["value"] for f in get(client, who, "/api/taxonomy").json()["types"]]
    assert ek.KIT_TYPE in types(ADMIN)
    assert ek.KIT_TYPE not in types(STAFF)
    switch_on(repo)
    assert ek.KIT_TYPE in types(STAFF)


def test_the_hubs_own_jobs_see_kits(repo):
    assert repo.get("bobcat-xdp") is not None
    assert JsonAssetRepository(settings.data_dir, kits=False).get("bobcat-xdp") is None


# ─────────────────────────────────────────────────────────── links and launch

def test_kit_and_demo_name_each_other_for_whoever_may_see_kits(client, repo):
    repo.set_enablement("bobcat-xdp", XDP, ["bobcat-ipl"], "user:" + ADMIN)
    kit = get(client, ADMIN, "/api/assets/bobcat-xdp").json()
    assert [d["asset_id"] for d in kit["for_demos"]] == ["bobcat-ipl"]
    assert kit["launch_label"] == "Launch on XDP Hub"
    demo = get(client, ADMIN, "/api/assets/bobcat-ipl").json()
    assert demo["enablement_kits"] == [{"asset_id": "bobcat-xdp", "title": "Bobcat XDP",
                                        "type": ek.KIT_TYPE,
                                        "launch_label": "Launch on XDP Hub"}]
    # Switched off: staff and partners see the demo without its kit.
    for who in (STAFF, PARTNER):
        assert get(client, who, "/api/assets/bobcat-ipl").json()["enablement_kits"] == []
    switch_on(repo)
    assert get(client, STAFF, "/api/assets/bobcat-ipl").json()["enablement_kits"]
    assert get(client, PARTNER, "/api/assets/bobcat-ipl").json()["enablement_kits"] == []


def test_the_launch_address_reaches_only_whoever_may_change_it(client, repo):
    repo.set_enablement("bobcat-xdp", XDP, [], "user:" + ADMIN)
    switch_on(repo)
    assert get(client, ADMIN, "/api/assets/bobcat-xdp").json()["launch_url"] == XDP
    staff = get(client, STAFF, "/api/assets/bobcat-xdp").json()
    assert staff["launch_url"] is None and staff["launch_label"] == "Launch on XDP Hub"


def test_launch_counts_and_redirects(client, repo):
    repo.set_enablement("bobcat-xdp", XDP, [], "user:" + ADMIN)
    switch_on(repo)
    r = get(client, STAFF, "/api/assets/bobcat-xdp/launch", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == XDP
    assert r.headers["cache-control"] == "no-store"
    events = [e for e in repo.usage_events() if e["event"] == "launch"]
    assert [(e["asset_id"], e["user"]) for e in events] == [("bobcat-xdp", STAFF)]
    assert "SECRET" not in json.dumps(events)
    assert repo._load("stats")["bobcat-xdp"]["launches"] == 1


def test_launch_without_a_link_or_on_a_demo_is_a_404(client, repo):
    assert get(client, ADMIN, "/api/assets/bobcat-xdp/launch",
               follow_redirects=False).status_code == 404
    assert get(client, ADMIN, "/api/assets/bobcat-ipl/launch",
               follow_redirects=False).status_code == 404


def test_kits_are_not_offered_as_related_demos(repo):
    related = [r.id for r in repo.related("bobcat-ipl")]
    assert "hill" in related and "bobcat-xdp" not in related


# ─────────────────────────────────────────────────────────── editing

def put(client, who, kit, body):
    return client.put(f"/api/assets/{kit}/enablement", json=body, headers=easyauth_headers(who))


def test_editing_needs_edit_metadata(client):
    assert put(client, STAFF, "bobcat-xdp", {"launch_url": XDP}).status_code == 403


def test_an_edit_is_saved_and_shown(client, repo):
    r = put(client, ADMIN, "bobcat-xdp", {"launch_url": " " + XDP + " ",
                                          "for_demos": ["bobcat-ipl", "bobcat-ipl"]})
    assert r.status_code == 200, r.text
    assert r.json() == {"launch_url": XDP, "launch_label": "Launch on XDP Hub",
                        "for_demos": ["bobcat-ipl"]}
    saved = repo._load(ek.FILE)["bobcat-xdp"]
    assert saved["by"] == "user:" + ADMIN
    assert [d.asset_id for d in repo.get("bobcat-xdp").for_demos] == ["bobcat-ipl"]


@pytest.mark.parametrize("body, words", [
    ({"launch_url": "http://xdp-hub.ptcxc.com/x"}, "https"),
    ({"launch_url": "https://a b"}, "spaces"),
    ({"for_demos": ["nope"]}, "no demo"),
    ({"for_demos": ["bobcat-xdp"]}, "another kit"),
])
def test_a_bad_edit_is_refused_with_words(client, body, words):
    r = put(client, ADMIN, "bobcat-xdp", body)
    assert r.status_code == 422 and words in r.json()["detail"]


def test_only_a_kit_takes_these_settings(client):
    assert put(client, ADMIN, "bobcat-ipl", {"launch_url": XDP}).status_code == 404


def test_another_host_reads_launch_app_and_none_is_no_button():
    assert ek.launch_label("https://example.com/app") == "Launch app"
    assert ek.launch_label(None) is None
    assert ek.clean_url("  ") is None


def test_the_admin_log_keeps_the_change_without_the_token(client, repo, monkeypatch):
    assert put(client, ADMIN, "bobcat-xdp", {"launch_url": XDP}).status_code == 200
    entries = [e for e in admin_log.read()["items"] if "enablement" in (e.get("path") or "")]
    assert entries, "the change is in the Admin log"
    text = json.dumps(entries)
    assert "SECRET-TOKEN" not in text
    assert "xdp-hub.ptcxc.com/launch/bobcat-industrial-interactive-app?" in text


def test_the_kits_file_feeds_the_catalogue(repo):
    """Another worker's edit must show at once (json_repo._CATALOGUE_OWNED)."""
    from backend.repositories import json_repo
    assert ek.FILE in json_repo._CATALOGUE_OWNED
    repo.set_enablement("bobcat-xdp", XDP, ["bobcat-ipl"], "user:" + ADMIN)
    fresh = JsonAssetRepository(settings.data_dir)
    assert [d.asset_id for d in fresh.get("bobcat-xdp").for_demos] == ["bobcat-ipl"]


def test_the_switch_is_an_admin_setting(client, repo):
    r = client.put("/api/admin/hub-settings", json={ek.SWITCH: True},
                   headers=easyauth_headers(ADMIN))
    assert r.status_code == 200 and r.json()[ek.SWITCH] is True
    assert repo.hub_settings()[ek.SWITCH] is True
    assert JsonAssetRepository(settings.data_dir).hub_settings()[ek.SWITCH] is True


def test_it_is_off_unless_turned_on(repo):
    assert repo.hub_settings()[ek.SWITCH] is False
    assert list(repo.list(AssetQuery()).items)


def test_a_kit_cannot_be_made_open(client, monkeypatch):
    import backend.routers.assets as assets_router
    monkeypatch.setattr(assets_router, "_not_customer_facing", lambda repo, asset_id: None)
    r = client.put("/api/assets/bobcat-xdp/access", json={"level": "open"},
                   headers=easyauth_headers(ADMIN))
    assert r.status_code == 422 and "always PTC Only" in r.json()["detail"]
