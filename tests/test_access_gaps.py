"""Access rules the other suites did not reach (coverage pass, 2026-11-28).

Each test names the rule it holds; together they close the branches of
`backend/access.py`, `backend/view_as.py` and the review gate of
`GET /api/assets/{id}` that no test exercised."""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from backend import access
from backend.access import ADMINS, EMPLOYEES, Perm
from backend.auth import AuthMode, CurrentUser
from backend.config import settings
from backend.file_safety import UnreadableFile
from tests.test_auth import easyauth_headers


@pytest.fixture(autouse=True)
def no_named_admins_or_curators(monkeypatch):
    """A developer's .env may name either; the rules are tested from zero."""
    for name in ("hub_admin_emails", "auth_curator_groups", "auth_curator_emails",
                 "auth_curator_oids"):
        monkeypatch.setattr(settings, name, "")


def person(email, **kw):
    return CurrentUser(email=email, is_authenticated=True, **kw)


# ───────────────────────────────────────────────────────── group changes
def test_two_names_with_the_same_slug_get_different_ids():
    first = access.create_group("QA Team", "", [], [], "a")
    second = access.create_group("QA-Team", "", [], [], "a")
    assert (first["id"], second["id"]) == ("qa-team", "qa-team-2")


def test_a_group_is_renamed_and_the_rename_is_audited():
    access.create_group("Reviewers", "old", [], [], "a")
    access.update_group("reviewers", "b", name="  Content reviewers ", description=" new ")
    group = next(g for g in access.load_state()["groups"] if g["id"] == "reviewers")
    assert (group["name"], group["description"]) == ("Content reviewers", "new")
    latest = access.audit_log()[0]
    assert latest["name"] == {"from": "Reviewers", "to": "Content reviewers"}


@pytest.mark.parametrize("name, message", [
    ("   ", "needs a name"),
    ("administrators", "already a group"),
])
def test_a_rename_is_refused_when_empty_or_taken(name, message):
    access.create_group("Reviewers", "", [], [], "a")
    with pytest.raises(access.AccessError, match=message):
        access.update_group("reviewers", "b", name=name)


def test_a_built_in_group_keeps_its_name_and_description():
    before = next(g for g in access.load_state()["groups"] if g["id"] == EMPLOYEES)
    access.update_group(EMPLOYEES, "a", name="Everyone", description="changed")
    after = next(g for g in access.load_state()["groups"] if g["id"] == EMPLOYEES)
    assert (after["name"], after["description"]) == (before["name"], before["description"])


# ──────────────────────────────────────────────────────────── audit log
def test_the_audit_log_skips_damaged_lines_and_honours_the_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(access, "_owned", lambda name: str(tmp_path / name))
    assert access.audit_log() == [], "no file yet"
    lines = [json.dumps({"action": f"a{i}"}) for i in range(5)]
    lines.insert(2, "{half a line")
    (tmp_path / access.AUDIT_FILE).write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert [e["action"] for e in access.audit_log()] == ["a4", "a3", "a2", "a1", "a0"]
    assert [e["action"] for e in access.audit_log(limit=2)] == ["a4", "a3"]


# ─────────────────────────────────────────── reading before writing back
def test_strict_reads_refuse_a_damaged_access_file(tmp_path, monkeypatch):
    """Written back, a damaged file read as the defaults would drop every
    custom group; a change must refuse instead (2026-11-26)."""
    monkeypatch.setattr(access, "_owned", lambda name: str(tmp_path / name))
    monkeypatch.setattr(access, "_cache", {})
    (tmp_path / access.STATE_FILE).write_text("{not json", encoding="utf-8")
    with pytest.raises(UnreadableFile):
        access.load_state(strict=True)
    with pytest.raises(UnreadableFile):
        access.create_group("New", "", [], [], "a")
    assert (tmp_path / access.STATE_FILE).read_text(encoding="utf-8") == "{not json"


def test_a_damaged_access_file_keeps_the_last_good_copy(tmp_path, monkeypatch):
    monkeypatch.setattr(access, "_owned", lambda name: str(tmp_path / name))
    monkeypatch.setattr(access, "_cache", {})
    access.create_group("Reviewers", "", [], [], "a")
    access.load_state()                                # cached: the good copy
    path = tmp_path / access.STATE_FILE
    path.write_text("{not json", encoding="utf-8")
    import os
    os.utime(path, (path.stat().st_atime, path.stat().st_mtime + 5))
    assert "reviewers" in [g["id"] for g in access.load_state()["groups"]]


def test_known_users_strict_raises_on_a_damaged_file(tmp_path, monkeypatch):
    """Written back, an unreadable list read as empty forgets everyone."""
    monkeypatch.setattr(access, "_owned", lambda name: str(tmp_path / name))
    (tmp_path / access.USERS_FILE).write_text("[{broken", encoding="utf-8")
    assert access.known_users() == []
    with pytest.raises(ValueError):
        access.known_users(strict=True)


def test_a_failed_sign_in_record_never_stops_the_sign_in(tmp_path, monkeypatch):
    monkeypatch.setattr(access, "_owned", lambda name: str(tmp_path / name))
    (tmp_path / access.USERS_FILE).write_text("[{broken", encoding="utf-8")
    access.record_sign_in(oid="o-1", email="ann@ptc.com", username=None, name="Ann",
                          external=False)                 # must not raise
    assert (tmp_path / access.USERS_FILE).read_text(encoding="utf-8") == "[{broken"


def test_a_custom_group_still_previews_when_the_employees_group_is_missing(monkeypatch):
    group = access.create_group("Reviewers", "", [Perm.MANAGE_HOME.value], [], "a")
    state = access.load_state()
    without = {**state, "groups": [g for g in state["groups"] if g["id"] != EMPLOYEES]}
    monkeypatch.setattr(access, "load_state", lambda strict=False: without)
    view = access.preview_profile(group["id"], access.ALL)
    assert view["label"] == "Reviewers"
    assert Perm.MANAGE_HOME.value in view["permissions"]


# ──────────────────────────────────────────────────────────────── view as
def test_an_api_token_may_never_start_a_preview():
    from backend import view_as
    token = person("svc@ptc.com", token_name="smoke")
    assert not view_as.may_start(token)


def test_a_preview_ends_even_when_the_admin_log_fails(monkeypatch):
    from backend import admin_log, view_as

    class Req:
        scope = {"session": {view_as.SESSION_KEY: {"group_id": ADMINS}}}

    def boom(*a, **kw):
        raise OSError("share gone")
    monkeypatch.setattr(admin_log, "record", boom)
    view_as._end(Req(), person("boss@ptc.com"), {"group_id": ADMINS}, "ended")
    assert view_as.SESSION_KEY not in Req.scope["session"]


# ───────────────────────────────────── a demo uploaded and not yet published
MAKER, ANN, BOSS = "maker@ptc.com", "ann@ptc.com", "boss@ptc.com"


@pytest.fixture
def review_client(tmp_path, monkeypatch):
    from app import app
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    (tmp_path / "mirror").mkdir()
    (tmp_path / "mirror" / "sharepoint.json").write_text(json.dumps([
        {"id": "new-kit", "type": "ldk", "title": "New kit", "products": ["Creo"],
         "source_item_id": "F-1"}]), encoding="utf-8")
    owned = tmp_path / "owned"
    owned.mkdir(exist_ok=True)
    (owned / "upload_review.json").write_text(json.dumps(
        {"F-1": {"status": "pending"}}), encoding="utf-8")
    (owned / "uploads.json").write_text(json.dumps([
        {"id": "u-1", "folder_id": "F-1", "uploaded_by": f"user:{MAKER}",
         "status": "pending"}]), encoding="utf-8")
    monkeypatch.setattr(settings, "auth_mode", AuthMode.EASYAUTH.value)
    monkeypatch.setattr(settings, "admin_username", "")
    monkeypatch.setattr(settings, "admin_password", "")
    monkeypatch.setattr(settings, "hub_admin_emails", BOSS)
    return TestClient(app, base_url="http://localhost")


@pytest.mark.parametrize("who, status", [(MAKER, 200), (BOSS, 200), (ANN, 404)])
def test_a_demo_waiting_for_review_is_seen_by_its_uploader_and_reviewers_only(
        review_client, who, status):
    r = review_client.get("/api/assets/new-kit", headers=easyauth_headers(who))
    assert r.status_code == status, r.text
    if status == 404:
        assert "waiting for review" in r.json()["detail"]


def test_a_demo_waiting_for_review_is_not_listed(review_client):
    r = review_client.get("/api/assets", headers=easyauth_headers(ANN))
    assert r.status_code == 200
    assert "new-kit" not in [a["id"] for a in r.json()["items"]]
