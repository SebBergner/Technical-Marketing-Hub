"""Users, groups and permissions -- who may do what in the Hub (2026-10-06).

Agreed with Liwei on 2026-10-05 and built in that order: a fixed catalogue of
permissions in code, groups created on the Admin page, membership kept by hand
there (not Entra groups), and a person's permissions the union of their
groups'. Every endpoint checks a permission on the server; the pages only hide
what a person could not use anyway.

The groups
----------
Three are built in and cannot be deleted:

* **Administrators** -- every permission, always. Members are listed on the
  Admin page, plus anyone named in the HUB_ADMIN_EMAILS app setting: the
  bootstrap, so a fresh deployment (or a mistake on the page) can never leave
  the Hub with nobody able to manage it.
* **PTC employees** -- automatic: everyone who signs in with a member account.
* **Partners** -- automatic: everyone who signs in with a guest account
  (`CurrentUser.is_partner`). They never open PTC Only content.

The two automatic groups have no member list; their permissions can be changed.
Any other group is created on the page, with its members typed as an email or
picked from the people who have signed in (`owned/users.json`).

Where it lives
--------------
`owned/access.json` (groups) and `owned/access_audit.jsonl` (every change, by
whom). Portal-authored like the rest of `owned/`, so no sync touches it, and
nothing here is ever written to SharePoint.

Who else gets in
----------------
* The local development principal (AUTH_MODE=disabled) has every permission
  except the Admin page's own two, so the Admin page still needs a real
  sign-in locally -- as it did before groups existed.
* The shared Admin sign-in (backend/admin_auth.py) has everything but
  Maintain content, which writes SharePoint columns and moves folders and so
  must be traceable to a person. It stays as a way in until ADMIN_PASSWORD is removed from the
  app settings (Liwei, 2026-10-06: kept for the transition).
* The curator settings (AUTH_CURATOR_GROUPS / _EMAILS / _OIDS) still grant
  Maintain content (editing metadata, before 2026-10-30), so nothing that
  worked before stops working.

Fewer, broader permissions (Liwei, 2026-10-30)
----------------------------------------------
Edit metadata, Manage content access, Review content, Archive content and See
archived content became one, **Maintain content**: the team that does one
does all of them. Run Brightcove migration joined **Run sync**. A saved group
holding any of the old ones holds the new one (`MERGED`).
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

from backend.config import settings

log = logging.getLogger(__name__)

STATE_FILE = "access.json"
AUDIT_FILE = "access_audit.jsonl"
USERS_FILE = "users.json"


class Perm(str, Enum):
    VIEW_HUB = "view_hub"
    PREVIEW = "preview"
    DOWNLOAD = "download"
    INTERNAL = "access_internal"
    CREATE_DEMO = "create_demo"
    UPLOAD = "upload_content"
    MAINTAIN = "maintain_content"
    TAG_COVERAGE = "tag_coverage"
    MANAGE_HOME = "manage_home"
    MANAGE_COLLECTIONS = "manage_collections"
    VIEW_GXC = "view_gxc"
    VIEW_REPORTS = "view_reports"
    VIEW_ROADMAP = "view_value_roadmap"
    RUN_SYNC = "run_sync"
    VIEW_ADMIN = "view_admin"
    MANAGE_USERS = "manage_users"


#: In the order the Admin page lists them, under its headings, with the words
#: it shows (grouped 2026-10-30).
CATALOGUE: list[tuple[str, list[tuple[Perm, str, str]]]] = [
    ("Viewing", [
        (Perm.VIEW_HUB, "View the Hub", "Sign in and browse, search and open demos."),
        (Perm.PREVIEW, "Preview files", "Open a demo's files in the preview."),
        (Perm.DOWNLOAD, "Download files", "Download a demo's files."),
        (Perm.INTERNAL, "Access PTC Only content",
         "Preview and download PTC Only demos: marked so on the Hub, or closed to "
         "partners in SharePoint. Never given to partner (guest) accounts."),
        (Perm.VIEW_GXC, "Access GXC videos",
         "Find, open and preview the videos in the GXC Video library, and download them "
         "when Admin -> GXC videos switches that on. Without it they are never listed "
         "or found; a PTC person opens one only through a personal link somebody shared, "
         "and the Hub records who passed it on. Never given to partner (guest) accounts."),
        (Perm.VIEW_ROADMAP, "Preview the Value Roadmap",
         "See a demo's Value Roadmap index -- processes, capabilities, value drivers, "
         "scenes -- and filter by them. AI-generated and not reviewed yet (2026-11-24), "
         "so for a test group first. Never given to partner (guest) accounts."),
        (Perm.VIEW_REPORTS, "View Hub activity",
         "See the Hub activity page: the most used content, the most active PTC "
         "people and team totals. Never partners' names."),
    ]),
    ("Contributing", [
        (Perm.UPLOAD, "Create new demo",
         "Create a demo -- a video or a demo kit, with its metadata -- on a "
         "destination platform. It is listed in the Hub at once: there is no review "
         "(Liwei, 2026-10-28). Never given to partner (guest) accounts."),
        (Perm.CREATE_DEMO, "Request new asset", "Submit a request for a new demo or asset."),
    ]),
    ("Maintaining content", [
        (Perm.MAINTAIN, "Maintain content",
         "Edit a demo's metadata, thumbnail and preview video (saved to SharePoint at "
         "once); mark demos PTC Only or Open and hide them; mark them Still current; "
         "archive and restore them (a SharePoint demo's folder moves into its library's "
         "_Archive, which only the team can open) and open archived ones; work through "
         "Content to review. Never given to partner (guest) accounts."),
        (Perm.TAG_COVERAGE, "Tag capability areas and releases",
         "On Dashboard -> Coverage: set which capability areas a demo covers and which "
         "release it shows, kept on the Hub (never written to SharePoint or Consensus), "
         "and count again at once. For product managers reviewing their areas. Never "
         "given to partner (guest) accounts."),
    ]),
    ("Administration", [
        (Perm.VIEW_ADMIN, "View Admin", "Open the Admin page: usage, content and sync status. "
         "Never given to partner (guest) accounts."),
        (Perm.MANAGE_HOME, "Manage the Home page",
         "Choose Featured demos and switch the Hub's display options."),
        (Perm.MANAGE_COLLECTIONS, "Manage Advanced Video Demos",
         "Create, change and delete Advanced Video Demos -- SharePoint videos played one "
         "after another -- in Admin -> Advanced Video Demos and on the Hub. Opens the Admin "
         "page at that tab alone, without View Admin. Never given to partner (guest) accounts."),
        (Perm.MANAGE_USERS, "Manage users & groups", "Create groups, add members, set "
         "permissions, upload the Consensus licence list, switch GXC downloads. Never given "
         "to partner (guest) accounts."),
        (Perm.RUN_SYNC, "Run sync & migration",
         "Sync SharePoint and Consensus, set the daily sync, and use the Brightcove "
         "migration page, which uploads videos to SharePoint. Never given to partner "
         "(guest) accounts."),
    ]),
]
ALL = frozenset(p.value for p in Perm)

#: Not offered on the Admin page while what they allow is hidden: Request New
#: Asset (Seb, 2026-10-28). A group keeps it; nothing shows it.
HIDDEN = frozenset({Perm.CREATE_DEMO.value})

#: Retired permissions and the one that took each over (Liwei, 2026-10-30).
MERGED = {"edit_metadata": Perm.MAINTAIN.value, "manage_content_access": Perm.MAINTAIN.value,
          "review_content": Perm.MAINTAIN.value, "archive_content": Perm.MAINTAIN.value,
          "view_archived": Perm.MAINTAIN.value, "run_migration": Perm.RUN_SYNC.value}

ADMINS, EMPLOYEES, PARTNERS = "administrators", "ptc-employees", "partners"

#: The Admin page's own permissions, which a local run does not get for free.
_ADMIN_ONLY = frozenset({Perm.VIEW_ADMIN.value, Perm.MANAGE_USERS.value})

#: All a partner may ever hold, whatever group they are in or
#: HUB_ADMIN_EMAILS says: administering the Hub stays with PTC accounts, the
#: usual rule for guests in a tenant (Liwei, 2026-10-14); nor do they upload
#: into PTC's libraries (2026-10-15), maintain content, see GXC or PTC Only
#: content, or the names on Hub activity (2026-10-30). Named as what is
#: allowed, so a permission added later is never a partner's by mistake.
PARTNER_ALLOWED = frozenset({Perm.VIEW_HUB.value, Perm.PREVIEW.value, Perm.DOWNLOAD.value,
                             Perm.CREATE_DEMO.value})
PARTNER_NEVER = ALL - PARTNER_ALLOWED

#: The team's Hub group, by name. Production calls it "Team Member" (Liwei,
#: 2026-10-29), not "TDD Team" as first written here.
TEAM = {"team member"}

#: A permission new to a saved access.json goes, once, to these Hub groups by
#: name as well as to Administrators (Liwei, 2026-10-28: Archive content for
#: the team; Maintain content took it over). Removed afterwards, it stays
#: removed (`catalogue`).
#: Not Access GXC videos (Liwei, 2026-10-30): its list is its own, and overlaps
#: the team's without matching it.
INTRODUCED_FOR = {Perm.MAINTAIN.value: TEAM,
                  # Coverage tagging (2026-12-14): the team, and PMs added later.
                  Perm.TAG_COVERAGE.value: TEAM}

#: A permission that already existed, given once to Hub groups by name
#: (Liwei, 2026-10-28: with review removed, the team marks demos Internal or
#: Open itself). Applied the first time a saved access.json is read after
#: this; `grants` records it, so a later removal stays removed.
GRANTED_ONCE = {"2026-10-28 manage content access": (Perm.MAINTAIN.value, TEAM)}

_EMPLOYEE_DEFAULT = [Perm.VIEW_HUB, Perm.PREVIEW, Perm.DOWNLOAD, Perm.INTERNAL,
                     Perm.CREATE_DEMO, Perm.VIEW_REPORTS]
_PARTNER_DEFAULT = [Perm.VIEW_HUB, Perm.PREVIEW, Perm.DOWNLOAD]

BUILTIN = {
    ADMINS: {"name": "Administrators", "auto": None,
             "description": "Every permission. Also everyone in HUB_ADMIN_EMAILS.",
             "permissions": sorted(ALL)},
    EMPLOYEES: {"name": "PTC employees", "auto": "members",
                "description": "Everyone who signs in with a PTC account.",
                "permissions": [p.value for p in _EMPLOYEE_DEFAULT]},
    PARTNERS: {"name": "Partners", "auto": "guests",
               "description": "Everyone who signs in with a guest account.",
               "permissions": [p.value for p in _PARTNER_DEFAULT]},
}

_lock = threading.RLock()
#: (path, mtime) -> state; checked on every request, so read once per change.
_cache: dict = {}


class AccessError(ValueError):
    """A change the rules do not allow; the message is for the Admin page."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _owned(name: str) -> str:
    return os.path.join(settings.data_dir, "owned", name)


def _norm_email(value: str | None) -> str:
    return (value or "").strip().lower()


_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _clean_perms(values) -> list[str]:
    """Known permissions only, a retired one read as the one that took it over."""
    return sorted({MERGED.get(str(v), str(v)) for v in values or []} & ALL)


# ───────────────────────────────────────────────────────────────── the store
def _defaults() -> dict:
    return {"groups": [dict(id=gid, builtin=True, members=[], **spec)
                       for gid, spec in BUILTIN.items()]}


#: The permissions that existed before access.json recorded its catalogue
#: (2026-10-14); a file without one was saved knowing exactly these.
_CATALOGUE_BEFORE_TRACKING = ALL - {"view_reports"}


def _normalise(state: dict) -> dict:
    """Built-ins always present and in front, Administrators always complete.

    A built-in group saved before a permission existed gains it if it is one
    of that group's defaults (2026-10-14, "View Hub activity" for PTC
    employees): `catalogue` records which permissions existed when the file
    was saved, so a default someone removed on purpose stays removed."""
    groups = [g for g in state.get("groups") or [] if isinstance(g, dict) and g.get("id")]
    by_id = {g["id"]: g for g in groups}
    known = set(state.get("catalogue") or _CATALOGUE_BEFORE_TRACKING)
    granted = set(state.get("grants") or [])
    out = []
    for gid, spec in BUILTIN.items():
        g = by_id.pop(gid, None) or dict(id=gid, members=[], permissions=spec["permissions"])
        g["permissions"] = list(g.get("permissions") or []) + [
            p for p in spec["permissions"] if p not in known]
        g.update(builtin=True, auto=spec["auto"], name=spec["name"],
                 description=spec["description"])
        if gid == ADMINS:
            g["permissions"] = sorted(ALL)
        if spec["auto"]:
            g["members"] = []
        out.append(g)
    for g in groups:
        if g["id"] in by_id:
            g.update(builtin=False, auto=None)
            name = (g.get("name") or "").strip().lower()
            g["permissions"] = list(g.get("permissions") or []) + [
                p for p, names in INTRODUCED_FOR.items() if p not in known and name in names]
            g["permissions"] += [p for key, (p, names) in GRANTED_ONCE.items()
                                 if key not in granted and name in names]
            out.append(g)
    for g in out:
        g["permissions"] = _clean_perms(g.get("permissions"))
        g["members"] = sorted({_norm_email(m) for m in g.get("members") or [] if _norm_email(m)})
        g.setdefault("description", "")
    return {**state, "groups": out, "catalogue": sorted(ALL),
            "grants": sorted(set(GRANTED_ONCE) | granted)}


def load_state(strict: bool = False) -> dict:
    """The groups. A missing file is the built-in groups.

    An unreadable one (2026-11-26): `strict` -- before a change is written
    back -- raises file_safety.UnreadableFile, so one bad read never saves
    the built-in groups plus one change over everyone's real groups. Reads
    for a permission check use the last good copy, or the built-in groups
    if there is none, logged."""
    from backend.file_safety import UnreadableFile, read_json
    path = _owned(STATE_FILE)
    cached = _cache.get(path)
    try:
        mtime = os.path.getmtime(path)
        if cached and cached[0] == mtime:
            return cached[1]
        state = _normalise(read_json(path, {}) or {})
    except FileNotFoundError:
        return _normalise(_defaults())
    except (OSError, UnreadableFile) as exc:
        if strict:
            if isinstance(exc, UnreadableFile):
                raise
            raise UnreadableFile(f"{path} could not be read: {exc}") from exc
        if cached:
            log.exception("could not read %s; using the last good copy", path)
            return cached[1]
        log.exception("could not read %s; using the built-in groups", path)
        return _normalise(_defaults())
    _cache[path] = (mtime, state)
    return state


def _save(state: dict, actor: str) -> dict:
    from backend.repositories.json_repo import _atomic_write   # the one safe writer
    state = _normalise({**state, "changed_by": actor, "changed_at": _now()})
    _atomic_write(_owned(STATE_FILE), state)
    _cache.pop(_owned(STATE_FILE), None)
    return state


def _audit(actor: str, action: str, group: dict, **detail) -> None:
    path = _owned(AUDIT_FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    entry = {"at": _now(), "actor": actor, "action": action,
             "group": group.get("id"), "group_name": group.get("name"), **detail}
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    log.info("access: %s %s %s by %s", action, group.get("id"), detail, actor)


def audit_log(limit: int = 200) -> list[dict]:
    """Newest first."""
    try:
        with open(_owned(AUDIT_FILE), encoding="utf-8") as fh:
            lines = fh.readlines()
    except OSError:
        return []
    out = []
    for line in reversed(lines):
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
        if len(out) >= limit:
            break
    return out


def _group(state: dict, group_id: str) -> dict:
    for g in state["groups"]:
        if g["id"] == group_id:
            return g
    raise KeyError(group_id)


def _slug(name: str, taken: set[str]) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "group"
    slug, n = base, 2
    while slug in taken:
        slug, n = f"{base}-{n}", n + 1
    return slug


def _check_members(members) -> list[str]:
    cleaned = sorted({_norm_email(m) for m in members or [] if _norm_email(m)})
    bad = [m for m in cleaned if not _EMAIL.match(m)]
    if bad:
        raise AccessError(f"Not an email address: {', '.join(bad)}")
    return cleaned


def create_group(name: str, description: str, permissions, members, actor: str) -> dict:
    name = (name or "").strip()
    if not name:
        raise AccessError("A group needs a name.")
    with _lock:
        state = load_state(strict=True)
        if any(g["name"].lower() == name.lower() for g in state["groups"]):
            raise AccessError(f"There is already a group called {name!r}.")
        group = {"id": _slug(name, {g["id"] for g in state["groups"]}), "name": name,
                 "description": (description or "").strip(),
                 "permissions": _clean_perms(permissions),
                 "members": _check_members(members)}
        state = _save({**state, "groups": state["groups"] + [group]}, actor)
        _audit(actor, "create", group, permissions=group["permissions"],
               members=group["members"])
        return _group(state, group["id"])


def update_group(group_id: str, actor: str, *, name: str | None = None,
                 description: str | None = None, permissions=None, members=None) -> dict:
    with _lock:
        state = load_state(strict=True)
        group = dict(_group(state, group_id))
        changes: dict = {}
        if name is not None and not group["builtin"]:
            name = name.strip()
            if not name:
                raise AccessError("A group needs a name.")
            if any(g["name"].lower() == name.lower() and g["id"] != group_id
                   for g in state["groups"]):
                raise AccessError(f"There is already a group called {name!r}.")
            if name != group["name"]:
                changes["name"] = {"from": group["name"], "to": name}
                group["name"] = name
        if description is not None and not group["builtin"]:
            group["description"] = description.strip()
        if permissions is not None:
            if group_id == ADMINS:
                raise AccessError("Administrators always have every permission.")
            new = _clean_perms(permissions)
            added, removed = sorted(set(new) - set(group["permissions"])), \
                sorted(set(group["permissions"]) - set(new))
            if added or removed:
                changes["permissions"] = {"added": added, "removed": removed}
            group["permissions"] = new
        if members is not None:
            if group["auto"]:
                raise AccessError(f"{group['name']} is filled automatically at sign-in.")
            new = _check_members(members)
            added, removed = sorted(set(new) - set(group["members"])), \
                sorted(set(group["members"]) - set(new))
            # A partner in Administrators administers nothing (PARTNER_NEVER),
            # so only PTC accounts count towards "somebody can still get in".
            if group_id == ADMINS and not any(
                    _is_internal_address(e) for e in set(new) | _bootstrap_admins()):
                raise AccessError("Administrators needs at least one PTC account while "
                                  "HUB_ADMIN_EMAILS names none: partners cannot "
                                  "administer the Hub.")
            if added or removed:
                changes["members"] = {"added": added, "removed": removed}
            group["members"] = new
        if not changes:
            return _group(state, group_id)
        groups = [group if g["id"] == group_id else g for g in state["groups"]]
        state = _save({**state, "groups": groups}, actor)
        _audit(actor, "update", group, **changes)
        return _group(state, group_id)


def delete_group(group_id: str, actor: str) -> None:
    with _lock:
        state = load_state(strict=True)
        group = _group(state, group_id)
        if group["builtin"]:
            raise AccessError(f"{group['name']} is built in and cannot be deleted.")
        _save({**state, "groups": [g for g in state["groups"] if g["id"] != group_id]}, actor)
        _audit(actor, "delete", group, permissions=group["permissions"],
               members=group["members"])


# ─────────────────────────────────────────────────────────── who is in what
def _is_internal_address(email: str) -> bool:
    """An address in the PTC domains -- the address half of CurrentUser.is_partner."""
    internal = {d.strip().lower() for d in settings.internal_email_domains.split(",") if d.strip()}
    return _norm_email(email).rsplit("@", 1)[-1] in internal


def _bootstrap_admins() -> set[str]:
    return {_norm_email(e) for e in (settings.hub_admin_emails or "").split(",")
            if _norm_email(e)}


def _identities(user) -> set[str]:
    return {_norm_email(v) for v in (user.email, getattr(user, "username", None))
            if _norm_email(v)}


def groups_of(user, state: dict | None = None) -> list[dict]:
    """The groups a signed-in person belongs to. Nobody, for anyone else."""
    if not user.is_authenticated:
        return []
    state = state or load_state()
    me = _identities(user)
    out = []
    for g in state["groups"]:
        if g["auto"] == "members":
            hit = not user.is_partner
        elif g["auto"] == "guests":
            hit = user.is_partner
        else:
            hit = bool(me & set(g["members"]))
            if g["id"] == ADMINS:
                hit = hit or bool(me & _bootstrap_admins())
        if hit:
            out.append(g)
    return out


def permissions_of(user) -> frozenset[str]:
    if user.is_dev_principal:
        return ALL - _ADMIN_ONLY
    perms: set[str] = set()
    for g in groups_of(user):
        perms.update(g["permissions"])
    if user.can_curate:
        # AUTH_CURATOR_* -- the way in before groups existed.
        perms.add(Perm.MAINTAIN.value)
    if user.is_partner:
        perms -= PARTNER_NEVER
    return frozenset(perms)


def preview_profile(group_id: str, real_permissions) -> dict | None:
    """What "View the Hub as this group" shows (A9, Liwei 2026-11-16): the
    group's permissions together with the real person's own -- a preview can
    lower what they may do, never raise it. None when the group is gone.

    * Partners: the white-list a real partner is held to, and treated as a
      partner (the real person's PTC address would say otherwise).
    * PTC employees: as themselves, not partners.
    * Administrators: only the overlap with the real person.
    * A hand-made group (Team Member...): together with PTC employees, as a
      real member is always also one (Liwei 2026-11-16).
    """
    try:
        group = _group(load_state(), group_id)
    except KeyError:
        return None
    perms = set(group["permissions"])
    partner = group.get("auto") == "guests"
    label = group["name"]
    if partner:
        perms -= PARTNER_NEVER
    elif not group.get("builtin"):
        try:
            perms |= set(_group(load_state(), EMPLOYEES)["permissions"])
            label = f"{group['name']} (with PTC employees)"
        except KeyError:
            pass
    return {"group_id": group["id"], "name": group["name"], "label": label,
            "partner": partner, "permissions": frozenset(perms & set(real_permissions))}


#: The shared Admin sign-in: everything but writing SharePoint columns, and
#: no GXC (B10, 2026-11-02: a shared password names nobody; D2 removes it).
ADMIN_SESSION_PERMS = ALL - {Perm.MAINTAIN.value, Perm.VIEW_GXC.value}


# ─────────────────────────────────────────────────────────── who signed in
def record_sign_in(*, oid: str, email: str | None, username: str | None,
                   name: str | None, external: bool) -> None:
    """Remember who has signed in, so the Admin page can offer them as members.

    PTC people only: partners are not recorded at all (meeting 2026-10-07,
    partners fully anonymous) -- a partner is still added to a group by
    typing their address. Best effort: a failure here must never stop a
    sign-in."""
    try:
        from backend.repositories.json_repo import _atomic_write
        if _Known(_norm_email(email) or None, _norm_email(username) or None,
                  bool(external)).is_partner:
            return
        from backend.file_safety import locked
        with _lock, locked(_owned(USERS_FILE)):
            users = known_users(strict=True)
            by_oid = {u.get("oid"): u for u in users}
            entry = by_oid.get(oid) or {"oid": oid, "first_seen": _now()}
            entry.update(email=_norm_email(email) or None,
                         username=_norm_email(username) or None,
                         name=name, external=bool(external), last_seen=_now())
            by_oid[oid] = entry
            _atomic_write(_owned(USERS_FILE),
                          sorted(by_oid.values(), key=lambda u: u.get("last_seen") or "",
                                 reverse=True))
    except Exception:                                      # noqa: BLE001
        log.exception("could not record the sign-in of %s", oid)


def known_users(strict: bool = False) -> list[dict]:
    """Everyone who has signed in. `strict` (before writing it back): a
    file that exists but cannot be read raises instead of reading as
    empty, which written back would forget everyone (2026-11-04)."""
    path = _owned(USERS_FILE)
    try:
        with open(path, encoding="utf-8") as fh:
            users = json.load(fh)
        return users if isinstance(users, list) else []
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        if strict:
            raise
        return []


def forget_partners() -> int:
    """Drop partners recorded before they were left out (2026-10-09); see
    activity.scrub_partners(). Returns how many were dropped."""
    from backend.file_safety import locked
    from backend.repositories.json_repo import _atomic_write
    with _lock, locked(_owned(USERS_FILE)):
        users = known_users(strict=True)
        keep = [u for u in users
                if not _Known(u.get("email"), u.get("username"), bool(u.get("external"))).is_partner]
        if len(keep) != len(users):
            _atomic_write(_owned(USERS_FILE), keep)
        return len(users) - len(keep)


@dataclass
class _Known:
    """A known user, shaped enough like CurrentUser for groups_of()."""
    email: str | None
    username: str | None
    external: bool
    is_authenticated: bool = True
    is_dev_principal: bool = False

    @property
    def is_partner(self) -> bool:
        from backend.auth import CurrentUser
        return CurrentUser(email=self.email or self.username,
                           external=self.external).is_partner


def users_view() -> list[dict]:
    """Everyone who has signed in, with the groups they fall into today."""
    state = load_state()
    out = []
    for u in known_users():
        groups = groups_of(_Known(u.get("email"), u.get("username"),
                                  bool(u.get("external"))), state)
        out.append({**u, "groups": [g["id"] for g in groups]})
    return out


def catalogue() -> list[dict]:
    """What the Admin page offers, each with its heading; HIDDEN left out."""
    return [{"id": p.value, "label": label, "description": text, "section": section}
            for section, perms in CATALOGUE for p, label, text in perms
            if p.value not in HIDDEN]
