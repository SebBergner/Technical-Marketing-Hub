"""Admin -> Consensus links (Liwei, 2026-11-29; services/consensus_link.py).

Every SharePoint video linked -- or not yet -- to its Consensus demo, and
every Consensus demo with the Hub copy that stands for it: how far the move
from Consensus to SharePoint has got, and links that look wrong. Reading it
needs View Admin. A link is set or removed with the video's own endpoint
(PUT /api/assets/{id}/consensus-link), which needs Maintain content and
writes SharePoint's ConsensusUUID column, from this tab or the Hub.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from backend.access import Perm
from backend.admin_auth import require_perm
from backend.deps import get_repo
from backend.repositories.base import AssetRepository
from backend.routers.assets import _consensus_demos
from backend.services import consensus_link as cl

router = APIRouter(prefix="/api/admin/consensus-links", tags=["admin"])


@router.get("", dependencies=[Depends(require_perm(Perm.VIEW_ADMIN))])
def consensus_links(repo: AssetRepository = Depends(get_repo)) -> dict:
    """The counts, every video with its link and its checks, every
    Consensus demo with what links it (cl.overview).

    The Consensus side is what the Hub would list, by the catalogue's own
    rules: no divested product (json_repo's funnel; measured on the
    2026-11-28 production copy, 53 of 505 synced demos, mostly ThingWorx),
    nothing retired, nothing hidden on the Admin page.
    """
    from backend.services import taxonomy
    demos = _consensus_demos(repo)
    hidden = repo._load("hidden") or {}
    identity = repo._load("identity") or {}
    listed = {d["id"] for d in demos
              if not taxonomy.is_excluded(d.get("products")) and d["id"] not in hidden
              and not (identity.get(d["id"]) or {}).get("retired_at")}
    return cl.overview(repo._load_mirror(), demos, listed)
