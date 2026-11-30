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

    The progress counts what the Hub would list, by the catalogue's own
    rules: no divested product (json_repo's funnel; measured on the
    2026-11-28 production copy, 53 of 505 synced Consensus demos, mostly
    ThingWorx), nothing retired, nothing hidden on the Admin page. What
    those rules leave out on either side comes too, marked with why, for
    the tab to show on request (Liwei, 2026-11-30).
    """
    demos = _consensus_demos(repo)
    reasons = cl.left_out_demos(demos, repo._load("hidden") or {},
                                repo._load("identity") or {})
    return cl.overview(repo._load_mirror(), demos, left_out=repo._left_out_videos(),
                       demo_left_out=reasons)
