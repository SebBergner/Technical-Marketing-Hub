"""The Dashboard's Coverage tab (Elio, 2026-12-11): what the Hub holds per
capability area and per release, for a product -- Creo first.

Reading is for whoever may see the Dashboard (View Hub activity: every PTC
employee, no partner). The counts come from the month's snapshot, not from
the catalogue on each visit (Liwei, 2026-12-14): backend/services/coverage.py.

Tagging -- a demo's capability areas and release, kept on the Hub -- is for
"Tag capability areas and releases" (the team by default; product managers
can be given it). Settings and AI suggestions are imported by whoever runs
the Hub's syncs.

Until Elio approves the tab, every call here also needs View Admin (Liwei,
2026-12-14): only administrators see Coverage at all. To open it to everyone,
drop the router's dependency below; each endpoint keeps its own permission.
"""
from __future__ import annotations

import logging
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from backend.access import Perm
from backend.admin_auth import require_perm
from backend.auth import principal_from_request
from backend.deps import get_repo
from backend.repositories.base import AssetRepository
from backend.services import coverage

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/coverage", tags=["coverage"],
                   dependencies=[Depends(require_perm(Perm.VIEW_ADMIN))])


def _bad(exc: Exception) -> HTTPException:
    return HTTPException(status_code=400, detail=str(exc))


def _rights(request: Request) -> dict:
    user = principal_from_request(request)
    return {"can_tag": user.can(Perm.TAG_COVERAGE.value),
            "can_configure": user.can(Perm.RUN_SYNC.value)}


@router.get("", dependencies=[Depends(require_perm(Perm.VIEW_REPORTS))])
def latest(request: Request, product: str = "Creo", day: str | None = None,
           repo: AssetRepository = Depends(get_repo)):
    """The product's newest snapshot (or the one taken on `day`), as this
    reader may see it, with the days there are snapshots of. `snapshot` is
    null before the first one is taken."""
    try:
        product = coverage._product(product)
        snap = coverage.load_snapshot(product, day)
    except coverage.CoverageError as exc:
        raise _bad(exc)
    if snap is not None:
        snap = coverage.for_reader(snap, getattr(repo, "gxc", True))
    return {"product": product, "products": list(coverage.PRODUCTS),
            "history": coverage.history(product), "next_due": coverage.next_due(),
            "snapshot": snap, **_rights(request)}


@router.post("/refresh")
def refresh(product: str = "Creo",
            actor: str = Depends(require_perm(Perm.TAG_COVERAGE))):
    """Count now instead of waiting for the month's snapshot: after tagging,
    so the Dashboard shows it. Counted over everything the Hub lists, GXC
    videos included, whoever asks (the snapshot is the Hub's)."""
    from backend.deps import build_repo
    try:
        snap = coverage.take_snapshot(build_repo(), product, actor)
    except coverage.CoverageError as exc:
        raise _bad(exc)
    return {"as_of": snap["as_of"], "demos": len(snap["rows"])}


@router.get("/review")
def review(product: str = "Creo",
           actor: str = Depends(require_perm(Perm.TAG_COVERAGE))):
    """Every demo of the product as it stands now -- tags and suggestions
    included -- for reviewers. Live, not the snapshot: they see their own
    changes at once. Over everything the Hub lists, GXC videos included,
    like the snapshot."""
    from backend.deps import build_repo
    try:
        cfg, rows = coverage.rows(build_repo(), product)
    except coverage.CoverageError as exc:
        raise _bad(exc)
    return {"product": cfg["product"], "settings": cfg, "rows": rows}


class TagIn(BaseModel):
    model_config = {"extra": "forbid"}
    areas: list[str] | None = None
    release: str | None = None


@router.put("/tags/{asset_id}")
def set_tag(asset_id: str, body: TagIn, product: str = "Creo",
            actor: str = Depends(require_perm(Perm.TAG_COVERAGE))):
    """Set a demo's capability areas and/or release on the Hub. A field
    sent as null goes back to the automatic value; a field not sent is
    kept. Returns the demo's row as it now counts."""
    from backend.deps import build_repo
    repo = build_repo()
    try:
        cfg = coverage.config(product)
        asset = next((a for a in coverage.demos(repo, cfg) if a.id == asset_id), None)
        if asset is None:
            raise HTTPException(status_code=404,
                                detail=f"No {cfg['product']} demo with id '{asset_id}'.")
        coverage.save_tag(repo, asset, body.model_dump(exclude_unset=True), actor, cfg)
    except coverage.CoverageError as exc:
        raise _bad(exc)
    log.info("coverage tags of %s set by %s: %s", asset_id, actor,
             body.model_dump(exclude_unset=True))
    return coverage.row(asset, cfg, date.today(), coverage.load_tags(),
                        coverage.load_suggestions())


@router.get("/settings", dependencies=[Depends(require_perm(Perm.VIEW_REPORTS))])
def get_settings(product: str = "Creo"):
    try:
        return coverage.config(product)
    except coverage.CoverageError as exc:
        raise _bad(exc)


@router.put("/settings")
def put_settings(values: dict, product: str = "Creo",
                 actor: str = Depends(require_perm(Perm.RUN_SYNC))):
    """Replace whole keys of a product's settings (releases, areas,
    own_versions, launch_window_days, freshness...); null restores the
    default. The next snapshot counts with them."""
    try:
        return coverage.save_config(product, values, actor)
    except coverage.CoverageError as exc:
        raise _bad(exc)


@router.post("/suggestions")
def post_suggestions(payload: dict, product: str = Query("Creo"),
                     actor: str = Depends(require_perm(Perm.RUN_SYNC))):
    """Import AI-suggested capability areas: {"source": "...", "items":
    {demo id: {"areas": [...], "confidence": "High|Medium|Low", "reason":
    "..."}}}. Replaces the product's earlier suggestions; reviewers'
    choices are never touched."""
    from backend.deps import build_repo
    try:
        return coverage.import_suggestions(build_repo(), payload, actor, product)
    except coverage.CoverageError as exc:
        raise _bad(exc)
