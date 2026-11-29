"""Who am I, and is access control actually switched on."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from backend import sync_notice
from backend.auth import ENFORCING_MODES, CurrentUser, get_current_user, security_warnings
from backend.config import settings

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/me")
def me(user: CurrentUser = Depends(get_current_user)):
    """The caller's identity and roles, plus any misconfiguration.

    `warnings` is the important field: it is non-empty when access control is
    weaker than it looks — most importantly when this is running on App Service
    with AUTH_MODE unset, which makes every caller a curator.

    `sync_alerts` (D4, 2026-11-29): the sources whose latest sync failed, for
    the notice at the top of the Hub -- only for View Admin or Maintain
    content (backend/sync_notice.py); everyone else gets no key at all, and
    costs nothing for it: the repository is opened only for those who see
    it. Here because the Hub already asks this on every load.
    """
    from backend import consensus_licenses
    extra = {}
    if sync_notice.may_see(user):
        from backend.deps import build_repo
        extra["sync_alerts"] = sync_notice.current(build_repo())
    return {
        "user": user.as_dict(),
        # On Elio's Consensus licence list: shown "Create DemoBoard" (2026-10-28).
        "consensus_licensed": consensus_licenses.is_licensed(user.email),
        "mode": settings.auth_mode,
        "enforcing": settings.auth_mode in ENFORCING_MODES,
        "curator_groups_configured": bool(settings.auth_curator_groups),
        "warnings": security_warnings(),
        **extra,
    }
