"""Advanced Video Demos: a curated, ordered list of videos (Liwei, 2026-11-29).

Consensus has playlist demos ("standard" / "advanced"): one demo that plays
a series of recorded videos in order. Elio asked for the same on the Hub now
that the videos themselves are uploaded to SharePoint one by one. Decided
with Liwei, 2026-11-29:

* **Who**: anyone with Edit metadata (Perm.MAINTAIN) creates, changes and
  deletes one. Everyone who can see the Hub can open it.
* **Where**: the Hub's own file, `owned/collections.json`. Nothing in
  SharePoint describes one, so no sync can rebuild it: it is owned data.
* **In the catalogue**: each one is a card of its own (`collection_row`),
  found by search and filters like any video. Its products, segment and
  language come from its videos, so there is nothing extra to fill in.
* **Its videos stay cards too**, each marked with the Advanced Video Demos
  it belongs to (`in_collections`); a video may be in several.
* **What a viewer sees** is worked out when the page is opened, from what
  that person may open (routers/collections.py): a GXC, archived or hidden
  video is left out and counted, as on a shared playlist.

Different from a My TMH playlist (services/playlists.py), which is one
person's, never listed in the catalogue, and has no player.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone

FILE = "collections"
#: Every Advanced Video Demo's id starts with this, so a card, a link or a
#: stats row can tell one from a SharePoint or Consensus demo by its id.
ID_PREFIX = "collection-"
SOURCE = "hub"
#: What the card and the page call one (Liwei / Elio, 2026-11-29).
LABEL = "Advanced Video Demo"
MAX_ITEMS = 50
MAX_TITLE = 120
MAX_DESCRIPTION = 2000


class CollectionError(ValueError):
    """Refused; the message is for the page."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def is_collection(asset_id: str | None) -> bool:
    return bool(asset_id) and asset_id.startswith(ID_PREFIX)


def _clean_title(title: str | None) -> str:
    title = " ".join((title or "").split())[:MAX_TITLE]
    if not title:
        raise CollectionError("Give the Advanced Video Demo a title.")
    return title


def _clean_description(text: str | None) -> str | None:
    text = (text or "").strip()[:MAX_DESCRIPTION]
    return text or None


def _clean_uuid(value: str | None) -> str | None:
    from backend.services.consensus_link import clean_uuid
    return clean_uuid(value)


def check_items(items: list[str] | None, catalogue: dict[str, dict]) -> list[str]:
    """The videos in order, once each; refuses anything that is not a
    SharePoint video in the catalogue -- a kit, a Consensus demo (it plays
    only in Consensus), another Advanced Video Demo, a typo."""
    out = list(dict.fromkeys(i for i in (items or []) if i))
    if len(out) > MAX_ITEMS:
        raise CollectionError(f"An Advanced Video Demo holds at most {MAX_ITEMS} videos.")
    bad = [i for i in out if is_collection(i)
           or (catalogue.get(i) or {}).get("type") != "video"
           or (catalogue.get(i) or {}).get("source") != "sharepoint"]
    if bad:
        raise CollectionError("Only SharePoint videos can be added: " + ", ".join(bad))
    return out


def _new_id(title: str, taken: set[str]) -> str:
    """Made from the title once, and kept when the title changes, so a
    shared link never breaks."""
    from backend.services.sharepoint_mapping import slugify
    return ID_PREFIX + slugify(title, {t[len(ID_PREFIX):] for t in taken})


# ──────────────────────────────────────────────────────────────── writes
def create(repo, title: str, description: str | None, items: list[str],
           actor: str, catalogue: dict[str, dict], consensus_uuid: str | None = None) -> dict:
    with repo._lock:
        records = repo._load(FILE) or {}
        clean = _clean_title(title)
        record = {"id": _new_id(clean, set(records) | set(catalogue)),
                  "title": clean, "description": _clean_description(description),
                  "items": check_items(items, catalogue),
                  "consensus_uuid": _clean_uuid(consensus_uuid),
                  "created_at": _now(), "created_by": actor,
                  "updated_at": _now(), "updated_by": actor}
        records[record["id"]] = record
        repo._save(FILE, records)
        repo._invalidate()
    return record


#: What an update may change: field -> cleaner (items checked separately).
_FIELDS = {"title": _clean_title, "description": _clean_description,
           "consensus_uuid": _clean_uuid}


def update(repo, collection_id: str, changes: dict, actor: str,
           catalogue: dict[str, dict]) -> dict:
    """Change the fields given; `items` replaces the whole list, in order."""
    with repo._lock:
        records = repo._load(FILE) or {}
        record = records.get(collection_id)
        if record is None:
            raise KeyError(collection_id)
        for key, clean in _FIELDS.items():
            if key in changes:
                record[key] = clean(changes[key])
        if "items" in changes:
            record["items"] = check_items(changes["items"], catalogue)
        record["updated_at"], record["updated_by"] = _now(), actor
        repo._save(FILE, records)
        repo._invalidate()
    return record


def delete(repo, collection_id: str) -> None:
    with repo._lock:
        records = repo._load(FILE) or {}
        if records.pop(collection_id, None) is None:
            raise KeyError(collection_id)
        repo._save(FILE, records)
        repo._invalidate()


# ─────────────────────────────────────────────────────── the catalogue
def collection_row(record: dict, by_id: dict[str, dict]) -> dict:
    """An Advanced Video Demo as a catalogue record, its facts drawn from
    its videos: their products (in order of first use), their most common
    segment and language, their total length, the first one's picture."""
    videos = [by_id[i] for i in record.get("items") or [] if i in by_id]
    shown = [v for v in videos if not v.get("archived")]
    products: list[str] = []
    for v in shown:
        for p in v.get("products") or []:
            if p not in products:
                products.append(p)

    def most_common(key: str):
        counts = Counter(v.get(key) for v in shown if v.get(key))
        return counts.most_common(1)[0][0] if counts else None

    durations = [v.get("duration_seconds") for v in shown]
    # Not a GXC video's picture: whoever may not see GXC must not see it here.
    cover = next((v.get("thumbnail_url") for v in shown
                  if v.get("thumbnail_url") and not v.get("gxc")), None)
    return {
        "id": record["id"], "type": "video", "source": SOURCE,
        "title": record["title"], "description": record.get("description"),
        "products": products, "segment": most_common("segment"),
        "language": most_common("language") or "en",
        "customer_facing": bool(shown) and all(v.get("customer_facing", True) for v in shown),
        "uploaded_at": (record.get("created_at") or "")[:10] or None,
        "date_stated": True,
        "duration_seconds": (sum(durations) if shown and all(durations) else None),
        "thumbnail_url": cover,
        "consensus_uuid": record.get("consensus_uuid"),
        # Search finds it by its videos' titles too.
        "search_text": " ".join(v.get("title") or "" for v in shown) or None,
        "video_count": len(shown),
        "collection": {"count": len(shown), "label": LABEL},
        "resources": [],
    }


def attach(rows: list[dict], records: dict) -> list[dict]:
    """The catalogue with each Advanced Video Demo added as a card, and
    each of its videos marked with the ones it belongs to."""
    if not records:
        return rows
    by_id = {r["id"]: r for r in rows}
    member: dict[str, list[dict]] = {}
    cards = []
    for record in sorted(records.values(), key=lambda r: r.get("title") or ""):
        cards.append(collection_row(record, by_id))
        for item in record.get("items") or []:
            member.setdefault(item, []).append({"id": record["id"], "title": record["title"]})
    out = [{**r, "in_collections": member[r["id"]]} if r["id"] in member else r
           for r in rows]
    return out + cards
