"""A SharePoint video linked to its Consensus demo (Liwei / Elio, 2026-11-29).

From now on a video is uploaded to SharePoint and the Hub shows that copy;
the same recording may also be a demo in Consensus. A person says which one
by filling the video folder's ConsensusUUID column -- on the Hub, from the
video's page (routers/assets.py, PUT .../consensus-link), which writes the
column. Matching by title or length was measured and is not reliable enough
to do on its own (docs/consensus-migration-notes.md; inventory 2026-10-09:
~7 coincidental SharePoint videos within 2 s of a Consensus one), so the
matcher only suggests (`suggestions`) and a person chooses.

Once linked (`link`):

* the Consensus demo leaves the catalogue -- one demo, shown once, played
  from SharePoint -- and its old Hub link opens the SharePoint video
  (json_repo.renamed_to);
* the SharePoint video's page offers the Consensus demo (`consensus_demo`),
  and Create DemoBoard works from its uuid as before.

Only videos link (a SharePoint video or an Advanced Video Demo), not kits:
a kit is a different thing from a recorded demo, and hiding the recording
behind it would lose it. A GXC video links but hides nothing: for anyone
without GXC access the Consensus demo would simply vanish.

Measured 2026-11-29 (read-only Graph query): ConsensusUUID and "Consensus
ID" are empty on every folder of Demo Video, GXC Video and Demo Catalog, so
reading the column changes nothing until someone links a video.
"""
from __future__ import annotations

import re

UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
#: The SharePoint column the link is written to (all three libraries have
#: it as a text column, checked 2026-11-29).
COLUMN = "ConsensusUUID"
SUGGESTIONS = 5


class LinkInvalid(ValueError):
    """Not a Consensus id; says why."""


def clean_uuid(value: str | None) -> str | None:
    """A uuid, lower case; also found inside a pasted Consensus link. Empty
    means no link."""
    value = (value or "").strip()
    if not value:
        return None
    found = UUID.search(value)
    if not found:
        raise LinkInvalid("That is not a Consensus demo id (a uuid such as "
                          "1a205c45-f61e-4818-b8d9-f8320eeecf97) or a link containing one.")
    return found.group(0).lower()


def _links(record: dict) -> bool:
    return (record.get("type") == "video" and record.get("source") != "consensus"
            and not record.get("gxc") and bool(record.get("consensus_uuid")))


def link(rows: list[dict]) -> list[dict]:
    """The catalogue with each linked Consensus demo taken out and named on
    the video that links it."""
    claimed = {}
    for r in rows:
        if _links(r):
            claimed.setdefault(r["consensus_uuid"].lower(), r["id"])
    if not claimed:
        return rows
    gone: dict[str, dict] = {}
    for r in rows:
        if r.get("source") == "consensus" and (r.get("consensus_uuid") or "").lower() in claimed:
            gone[r["consensus_uuid"].lower()] = r
    if not gone:
        return rows
    out = []
    for r in rows:
        uuid = (r.get("consensus_uuid") or "").lower()
        if r.get("source") == "consensus" and uuid in gone:
            continue
        if _links(r) and uuid in gone:
            demo = gone[uuid]
            r = {**r, "consensus_demo": {"id": demo["id"], "title": demo.get("title"),
                                         "internal_title": demo.get("internal_title"),
                                         "url": demo.get("web_url")}}
        out.append(r)
    return out


def demo_row(demo: dict, linked_to: str | None = None, score: float | None = None) -> dict:
    """A Consensus demo as the link picker lists it."""
    return {"uuid": demo.get("consensus_uuid"), "id": demo.get("id"),
            "title": demo.get("title"), "internal_title": demo.get("internal_title"),
            "language": demo.get("language") or "en",
            "duration_seconds": demo.get("duration_seconds"),
            "url": demo.get("web_url"), "linked_to": linked_to,
            "score": None if score is None else round(score, 2)}


def score(title: str, other: str) -> float:
    """How alike two titles are: the matcher's similarity, or -- when every
    word of this title is in the other -- most of a match even so. Consensus
    names a playlist's parts after the playlist ("PTC NEXT - Spring 2026 -
    Codebeamer Demonstration Spotlight Streams" for the SharePoint video
    "Codebeamer Streams"), which whole-title similarity ranks low."""
    from backend.services.consensus_match import normalise, similarity
    mine = set(normalise(title).split())
    theirs = set(normalise(other).split())
    contained = len(mine & theirs) / len(mine) if mine else 0.0
    return max(similarity(title, other), 0.9 * contained)


def suggestions(title: str, demos: list[dict], linked: dict[str, str],
                limit: int = SUGGESTIONS) -> list[dict]:
    """The Consensus demos whose titles are closest to this one, best
    first: suggestions for a person to check, never a link by themselves."""
    from backend.services.consensus_match import MATCH_THRESHOLD
    scored = [(score(title, d.get("title") or ""), d) for d in demos
              if d.get("consensus_uuid")]
    scored = [s for s in scored if s[0] >= MATCH_THRESHOLD * 0.8]
    scored.sort(key=lambda s: -s[0])
    return [demo_row(d, linked.get(d["consensus_uuid"].lower()), score)
            for score, d in scored[:limit]]


def search(text: str, demos: list[dict], linked: dict[str, str], limit: int = 20) -> list[dict]:
    """Consensus demos whose title, internal title or uuid has every word;
    the one demo, when the text holds a uuid (a pasted id or link)."""
    found = UUID.search(text or "")
    if found:
        uuid = found.group(0).lower()
        return [demo_row(d, linked.get(uuid)) for d in demos
                if (d.get("consensus_uuid") or "").lower() == uuid]
    words = [w for w in re.findall(r"[a-z0-9-]+", (text or "").lower()) if w]
    if not words:
        return []
    out = []
    for d in demos:
        hay = " ".join(str(d.get(k) or "") for k in ("title", "internal_title",
                                                     "consensus_uuid")).lower()
        if all(w in hay for w in words):
            out.append(demo_row(d, linked.get((d.get("consensus_uuid") or "").lower())))
            if len(out) >= limit:
                break
    return out
