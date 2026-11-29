"""D4 (Liwei, 2026-11-29): the sync-failure notice at the top of the Hub and
Admin pages -- who is told, what clears it, and that each source stands alone.

The browser only renders what the server sends; who sees the notice is decided
here, by whether /api/auth/me carries `sync_alerts` at all.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from backend import access, sync_notice
from backend.auth import AuthMode
from backend.config import settings
from backend.repositories.json_repo import JsonAssetRepository
from tests.test_auth import easyauth_headers

ADMIN, KEEPER, STAFF, PARTNER = ("boss@ptc.com", "keeper@ptc.com", "someone@ptc.com",
                                 "p@partner.it")


@pytest.fixture
def client(monkeypatch):
    from app import app
    monkeypatch.setattr(settings, "auth_mode", AuthMode.EASYAUTH.value)
    monkeypatch.setattr(settings, "admin_username", "")
    monkeypatch.setattr(settings, "admin_password", "")
    monkeypatch.setattr(settings, "hub_admin_emails", ADMIN)
    access.create_group("Keepers", "", [access.Perm.MAINTAIN.value], [KEEPER], "t")
    # A partner in a group that grants everything still gets none of it.
    access.create_group("Everything", "", sorted(access.ALL), [PARTNER], "t")
    return TestClient(app, base_url="http://localhost")


@pytest.fixture
def repo():
    return JsonAssetRepository(settings.data_dir)


def alerts(client, who):
    return client.get("/api/auth/me", headers=easyauth_headers(who)).json().get("sync_alerts")


def test_nothing_failed_means_an_empty_list_for_those_who_may_see(client, repo):
    repo.record_sync_attempt("sharepoint", ok=True, summary={"indexed": 3})
    assert alerts(client, ADMIN) == []
    assert alerts(client, KEEPER) == []


def test_a_failure_is_told_to_view_admin_and_maintain_content(client, repo):
    repo.record_sync_attempt("sharepoint", ok=False, error="Graph said 403: Access denied")
    for who in (ADMIN, KEEPER):
        [a] = alerts(client, who)
        assert a["source"] == "sharepoint" and a["label"] == "SharePoint"
        assert a["error"] == "Graph said 403: Access denied"
        assert a["at"] == repo.sync_state("sharepoint")["last_attempt_at"]


def test_never_to_ordinary_staff_or_partners(client, repo):
    repo.record_sync_attempt("sharepoint", ok=False, error="boom")
    for who in (STAFF, PARTNER):
        body = client.get("/api/auth/me", headers=easyauth_headers(who)).json()
        assert "sync_alerts" not in body, who
        assert "boom" not in str(body)


def test_never_to_an_api_token_or_a_partner_whatever_they_hold():
    everything = lambda perm: True                                   # noqa: E731
    assert not sync_notice.may_see(SimpleNamespace(token_name="ci", is_partner=False,
                                                   can=everything))
    assert not sync_notice.may_see(SimpleNamespace(token_name=None, is_partner=True,
                                                   can=everything))


def test_a_later_success_clears_it(client, repo):
    repo.record_sync_attempt("sharepoint", ok=False, error="boom")
    assert len(alerts(client, ADMIN)) == 1
    repo.record_sync_attempt("sharepoint", ok=True, summary={"indexed": 3})
    assert alerts(client, ADMIN) == []


def test_each_source_stands_alone(client, repo):
    repo.record_sync_attempt("sharepoint", ok=False, error="sp down")
    repo.record_sync_attempt("consensus", ok=True, summary={"api": "v2"})
    assert [a["source"] for a in alerts(client, ADMIN)] == ["sharepoint"]

    # Consensus failing does not bring back SharePoint, which has recovered.
    repo.record_sync_attempt("sharepoint", ok=True, summary={"indexed": 3})
    repo.record_sync_attempt("consensus", ok=False, error="token expired")
    [a] = alerts(client, ADMIN)
    assert (a["source"], a["label"], a["error"]) == ("consensus", "Consensus", "token expired")

    # Both at once: both told.
    repo.record_sync_attempt("sharepoint", ok=False, error="sp down again")
    assert [a["source"] for a in alerts(client, ADMIN)] == ["sharepoint", "consensus"]


def test_a_library_that_failed_alone_is_named(client, repo):
    """The catalogue synced, GXC Video did not: until now that was only in the
    run's summary."""
    repo.record_sync_attempt("sharepoint", ok=True, summary={
        "indexed": 3, "demo_video": {"ok": True}, "gxc_video": {"ok": False, "error": "403"},
        "vm_pages": {"ok": None, "skipped": "not configured"}})
    [a] = alerts(client, ADMIN)
    assert a["source"] == "sharepoint/gxc_video"
    assert a["label"] == "SharePoint · GXC Video" and a["error"] == "403"
    repo.record_sync_attempt("sharepoint", ok=True, summary={
        "indexed": 3, "gxc_video": {"ok": True}})
    assert alerts(client, ADMIN) == []


def test_a_failed_run_does_not_repeat_the_last_good_runs_parts(client, repo):
    """A failed run keeps the previous `last_result`; only the failure is told."""
    repo.record_sync_attempt("sharepoint", ok=True, summary={"gxc_video": {"ok": False,
                                                                           "error": "old"}})
    repo.record_sync_attempt("sharepoint", ok=False, error="new")
    assert [(a["source"], a["error"]) for a in alerts(client, ADMIN)] == [("sharepoint", "new")]


def test_the_error_is_one_short_line(client, repo):
    repo.record_sync_attempt("consensus", ok=False, error="x" * 290 + "\n\n  tail")
    [a] = alerts(client, ADMIN)
    assert len(a["error"]) == sync_notice.ERROR_CHARS and a["error"].endswith("…")
    assert "\n" not in a["error"]


def test_a_scheduled_run_counts_the_same_as_a_manual_one(client, repo, monkeypatch):
    """The daily sync calls the same run_sync as the button (backend/auto_sync.py),
    which records the attempt either way."""
    from backend.routers import graph

    def broken(*_a, **_k):
        raise ValueError("This sync would shrink the mirror")
    monkeypatch.setattr(graph, "sync_catalogue", broken)
    with pytest.raises(ValueError):
        graph.run_sync(object(), repo, "schedule")
    [a] = alerts(client, ADMIN)
    assert a["source"] == "sharepoint" and "shrink" in a["error"]


def test_the_admin_overview_carries_the_same_list(client, repo):
    repo.record_sync_attempt("consensus", ok=False, error="token expired")
    body = client.get("/api/admin/overview", headers=easyauth_headers(ADMIN)).json()
    assert body["sync_alerts"] == alerts(client, ADMIN)


def test_a_state_that_cannot_be_read_never_breaks_the_page(client, monkeypatch):
    def unreadable(self, source):
        raise OSError("share unavailable")
    monkeypatch.setattr(JsonAssetRepository, "sync_state", unreadable)
    r = client.get("/api/auth/me", headers=easyauth_headers(ADMIN))
    assert r.status_code == 200 and r.json()["sync_alerts"] == []
