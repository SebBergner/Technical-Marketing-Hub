"""Advanced Video Demos (services/collections.py; Liwei / Elio, 2026-11-29).

Anyone who can see the Hub opens one; Manage Advanced Video Demos makes,
changes and deletes them -- in Admin -> Advanced Video Demos or on the Hub
(Liwei, 2026-11-29: its own permission, not Edit metadata) -- and every
change is in the Admin log (admin_log.WATCHED).
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.access import Perm
from backend.admin_auth import require_perm
from backend.deps import CurrentUser, get_current_user, get_repo
from backend.repositories.base import AssetRepository
from backend.services import collections as co

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/collections", tags=["collections"])
EDIT = Depends(require_perm(Perm.MANAGE_COLLECTIONS))


def _store(repo: AssetRepository) -> dict:
    load = getattr(repo, "_load", None)
    if load is None:
        raise HTTPException(status_code=501, detail="needs the file-backed catalogue")
    return load(co.FILE) or {}


def _catalogue(repo: AssetRepository) -> dict[str, dict]:
    return {r["id"]: r for r in repo._load_mirror()}


def _main_video(asset) -> str | None:
    """The video a chapter plays: the one the demo page plays (detail.js)."""
    videos = [r for r in asset.resources if r.kind == "video" and r.item_id
              and not r.hub_thumbnail]
    pick = (next((r for r in videos if r.name == asset.main_video), None)
            or next((r for r in videos if r.audience == "customer_facing"), None)
            or (videos[0] if videos else None))
    return pick.item_id if pick else None


def _chapter(asset, user: CurrentUser) -> dict:
    """A video as one part of the list: its card, and what to play -- not
    when its files are closed to this person (PTC Only, a partner), as on
    the video's own page."""
    from backend.routers.assets import _locked_for
    out = asset.model_dump(mode="json", exclude={"resources", "value_roadmap", "value_index",
                                                 "vm", "overview"})
    locked = _locked_for(user, asset)
    out["play_item_id"] = None if locked else _main_video(asset)
    out["files_locked"] = bool(locked)
    return out


@router.get("")
def list_collections(repo: AssetRepository = Depends(get_repo),
                     user: CurrentUser = Depends(get_current_user)):
    """Every Advanced Video Demo, by title: for the editor's lists and
    Admin -> Advanced Video Demos. `shown` counts the videos its card plays
    (not archived, hidden or gone); the rest are `unavailable`."""
    records = sorted(_store(repo).values(), key=lambda r: (r.get("title") or "").lower())
    items = []
    for r in records:
        ids = r.get("items") or []
        card = repo.get(r["id"])
        shown = (card.collection or {}).get("count", 0) if card else 0
        items.append({"id": r["id"], "title": r["title"], "count": len(ids), "items": ids,
                      "shown": shown, "unavailable": len(ids) - shown,
                      "duration_seconds": card.duration_seconds if card else None,
                      "consensus_uuid": r.get("consensus_uuid"),
                      "consensus_demo": card.consensus_demo if card else None,
                      "created_at": r.get("created_at"), "created_by": r.get("created_by"),
                      "updated_at": r.get("updated_at"), "updated_by": r.get("updated_by")})
    return {"items": items, "may_edit": user.can(Perm.MANAGE_COLLECTIONS)}


@router.get("/{collection_id}")
def open_collection(collection_id: str, repo: AssetRepository = Depends(get_repo),
                    user: CurrentUser = Depends(get_current_user)):
    """One Advanced Video Demo as this person may see it: its videos in
    order, each with the file to play, and how many others it holds."""
    record = _store(repo).get(collection_id)
    if record is None:
        raise HTTPException(status_code=404, detail="No such Advanced Video Demo.")
    visible = []
    for item in repo.summaries(record.get("items") or []):
        asset = repo.get(item.id)
        if asset is not None:
            visible.append(_chapter(asset, user))
    card = repo.get(collection_id)
    may_edit = user.can(Perm.MANAGE_COLLECTIONS)
    return {"id": record["id"], "title": record["title"],
            "description": record.get("description"),
            "consensus_uuid": record.get("consensus_uuid"),
            "consensus_demo": card.consensus_demo if card else None,
            "products": card.products if card else [],
            "segment": card.segment if card else None,
            "updated_at": record.get("updated_at"),
            "items": visible,
            "unavailable": len(record.get("items") or []) - len(visible),
            "may_edit": may_edit,
            # The editor reorders the whole list, hidden videos included.
            "item_ids": record.get("items") or [] if may_edit else None}


class CollectionIn(BaseModel):
    title: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=5000)
    items: list[str] | None = Field(default=None, max_length=co.MAX_ITEMS * 2)
    #: The Consensus playlist demo it stands for, if any: that demo then
    #: leaves the catalogue (services/consensus_link.py).
    consensus_uuid: str | None = Field(default=None, max_length=500)


def _refuse(exc: Exception):
    from backend.services.consensus_link import LinkInvalid
    if isinstance(exc, KeyError):
        raise HTTPException(status_code=404, detail="No such Advanced Video Demo.")
    if isinstance(exc, (co.CollectionError, LinkInvalid)):
        raise HTTPException(status_code=422, detail=str(exc))
    raise exc


@router.post("", status_code=201)
def create_collection(body: CollectionIn, repo: AssetRepository = Depends(get_repo),
                      actor: str = EDIT):
    _store(repo)
    try:
        record = co.create(repo, body.title or "", body.description, body.items or [],
                           actor, _catalogue(repo), body.consensus_uuid)
    except Exception as exc:          # noqa: BLE001 -- _refuse re-raises the rest
        _refuse(exc)
    log.info("Advanced Video Demo %s created by %s", record["id"], actor)
    return record


@router.patch("/{collection_id}")
def change_collection(collection_id: str, body: CollectionIn,
                      repo: AssetRepository = Depends(get_repo), actor: str = EDIT):
    _store(repo)
    try:
        record = co.update(repo, collection_id, body.model_dump(exclude_unset=True), actor,
                           _catalogue(repo))
    except Exception as exc:          # noqa: BLE001
        _refuse(exc)
    log.info("Advanced Video Demo %s changed by %s", collection_id, actor)
    return record


@router.delete("/{collection_id}", status_code=204)
def delete_collection(collection_id: str, repo: AssetRepository = Depends(get_repo),
                      actor: str = EDIT):
    _store(repo)
    try:
        co.delete(repo, collection_id)
    except Exception as exc:          # noqa: BLE001
        _refuse(exc)
    log.info("Advanced Video Demo %s deleted by %s", collection_id, actor)
