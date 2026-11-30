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
from collections import Counter
from functools import lru_cache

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


@lru_cache(maxsize=16384)
def _shape(title: str) -> tuple[frozenset, Counter, int]:
    """A title's words, letters and length after the matcher's normalising."""
    from backend.services.consensus_match import normalise
    text = normalise(title)
    return frozenset(text.split()), Counter(text), len(text)


def _could_reach(title: str, other: str, floor: float) -> bool:
    """False only when `score` cannot reach `floor`: every part of it is at
    most its value here (word overlap, the letter-count bound on the
    sequence ratio, containment), so skipping saves the slow comparison and
    changes no result. Measured 2026-11-29: Admin -> Consensus links for 471
    videos x 498 demos took 20 s without it."""
    from backend.services.consensus_match import _SEQUENCE_WEIGHT
    words, letters, size = _shape(title)
    words2, letters2, size2 = _shape(other)
    if not words or not words2:
        return False
    shared = len(words & words2)
    if max(shared / len(words | words2), 0.9 * shared / len(words)) >= floor:
        return True
    # The sequence ratio is at most 2*min/(sum) of the lengths, and at most
    # the share of letters the two have in common: cheapest first.
    need = floor / _SEQUENCE_WEIGHT * (size + size2) / 2.0
    if min(size, size2) < need:
        return False
    common = sum(min(n, letters2.get(ch, 0)) for ch, n in letters.items())
    return common >= need


def suggestions(title: str, demos: list[dict], linked: dict[str, str],
                limit: int = SUGGESTIONS) -> list[dict]:
    """The Consensus demos whose titles are closest to this one, best
    first: suggestions for a person to check, never a link by themselves."""
    from backend.services.consensus_match import MATCH_THRESHOLD
    floor = MATCH_THRESHOLD * 0.8
    scored = [(score(title, d.get("title") or ""), d) for d in demos
              if d.get("consensus_uuid") and _could_reach(title, d.get("title") or "", floor)]
    scored = [s for s in scored if s[0] >= floor]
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


# ── Admin -> Consensus links: every link at once (Liwei, 2026-11-29) ────────
#: Below this a linked demo's title is not even one the picker would suggest
#: (`suggestions`), so the page asks a person to look again.
def _differs(value: float) -> bool:
    from backend.services.consensus_match import MATCH_THRESHOLD
    return value < MATCH_THRESHOLD * 0.8


def _kind(record: dict) -> str:
    if record.get("source") == "hub":
        return "Advanced Video Demo"
    return "GXC video" if record.get("gxc") else "SharePoint video"


#: A title's closest Consensus demos, linked or not, kept while the Consensus
#: list is the same object (json_repo caches a mirror file until it changes):
#: the page's first load compares every video with every demo, ~2 s for
#: 471 x 498 measured 2026-11-29; later loads only look the answers up.
_CLOSEST: dict = {"demos": None, "top": {}}


def _closest(title: str, demos: list[dict]) -> list[dict]:
    if _CLOSEST["demos"] is not demos:
        _CLOSEST.update(demos=demos, top={})
    top = _CLOSEST["top"].get(title)
    if top is None:
        top = _CLOSEST["top"][title] = suggestions(title, demos, {})
    return top


#: Why a record the sync found is not in the Hub's lists, in the order
#: they are named when more than one applies (Liwei, 2026-11-30).
LEFT_OUT = ("divested", "retired", "hidden")


def left_out_reason(record: dict, hidden: dict, identity: dict) -> str | None:
    """"divested", "retired" or "hidden" -- the catalogue funnel's own rules
    (json_repo._build_mirror) -- or None for a record the Hub lists."""
    from backend.services import taxonomy
    if taxonomy.is_excluded(record.get("products")):
        return "divested"
    if (identity.get(record.get("id")) or {}).get("retired_at"):
        return "retired"
    if record.get("id") in hidden:
        return "hidden"
    return None


def left_out_demos(demos: list[dict], hidden: dict, identity: dict) -> dict[str, str]:
    """Consensus demo id -> why the Hub does not list it."""
    out = {}
    for d in demos:
        why = left_out_reason(d, hidden, identity)
        if why:
            out[d["id"]] = why
    return out


def overview(rows: list[dict], demos: list[dict], listed: set[str] | None = None,
             left_out: list[dict] | None = None,
             demo_left_out: dict[str, str] | None = None) -> dict:
    """Every SharePoint video and Advanced Video Demo with its link, every
    Consensus demo with the Hub copies that link it, and the counts.

    `rows` is the catalogue as the person sees it (linked Consensus demos
    already taken out); `demos` every Consensus demo the last sync found
    (public, published, not archived in Consensus); `listed` the ids of
    those the Hub would list -- not a divested product, retired or hidden
    (Liwei, 2026-11-30: the progress counts only what can move). A link to
    one outside it still shows its demo; it is only left out of the Consensus
    side and the suggestions.
    Each link is checked three ways -- nothing here changes one:

    * ``unknown``: no Consensus demo the Hub has carries that uuid
      (unpublished, private, mistyped, or a video's uuid, not a demo's);
    * ``titles_differ``: the titles are further apart than any the picker
      suggests;
    * ``shared``: more than one video or list carries the same uuid (the Hub
      refuses that, but SharePoint's column can be typed into directly).

    An unlinked video gets the closest Consensus demo nobody links yet as a
    suggestion, for a person to check -- never a link by itself.

    Left out, to be looked at (Liwei, 2026-11-30, "so nothing slips
    through"): `left_out` holds the SharePoint videos the catalogue drops,
    each with its ``left_out`` reason, and `demo_left_out` the reason for
    each Consensus demo outside `listed`. Both come back marked, never
    counted in the progress, never suggested; a left-out video's link is
    still checked, and one uuid on a listed and a left-out video is
    ``shared``.
    """
    videos = [r for r in rows if r.get("type") == "video"
              and r.get("source") in ("sharepoint", "hub")
              and not str(r.get("id", "")).startswith("page-")]
    shown_ids = {v["id"] for v in videos}
    dropped = [v for v in (left_out or []) if v["id"] not in shown_ids]
    by_uuid = {(d.get("consensus_uuid") or "").lower(): d for d in demos
               if d.get("consensus_uuid")}
    # `claimed`: the links the Hub acts on (a left-out video hides nothing);
    # `everyone`: every video carrying the uuid, for the checks.
    claimed: dict[str, list[dict]] = {}
    everyone: dict[str, list[dict]] = {}
    for v in videos + dropped:
        uuid = (v.get("consensus_uuid") or "").lower()
        if uuid:
            everyone.setdefault(uuid, []).append(v)
            if not v.get("left_out"):
                claimed.setdefault(uuid, []).append(v)
    demo_left_out = demo_left_out or {}
    if listed is None:
        listed = {d.get("id") for d in demos if d.get("id") not in demo_left_out}
    free = [d for u, d in by_uuid.items() if u not in claimed and d.get("id") in listed]

    out_videos = []
    for v in videos + dropped:
        uuid = (v.get("consensus_uuid") or "").lower() or None
        row = {"id": v["id"], "title": v.get("title"), "kind": _kind(v),
               "gxc": bool(v.get("gxc")), "archived": bool(v.get("archived")),
               "duration_seconds": v.get("duration_seconds"),
               "consensus_uuid": uuid, "demo": None, "score": None,
               "problems": [], "suggestion": None, "left_out": v.get("left_out")}
        if uuid:
            demo = by_uuid.get(uuid)
            if demo is None:
                row["problems"].append("unknown")
            else:
                value = score(v.get("title") or "", demo.get("title") or "")
                row["demo"] = demo_row(demo, score=value)
                row["demo"]["left_out"] = demo_left_out.get(demo.get("id"))
                row["score"] = round(value, 2)
                if _differs(value):
                    row["problems"].append("titles_differ")
            if len(everyone[uuid]) > 1:
                row["problems"].append("shared")
                row["shared_with"] = [{"id": o["id"], "title": o.get("title"),
                                       "left_out": o.get("left_out")}
                                      for o in everyone[uuid] if o["id"] != v["id"]]
        elif v.get("source") == "sharepoint" and not v.get("left_out"):
            title = v.get("title") or ""
            top = _closest(title, demos)
            best = next((d for d in top if (d["uuid"] or "").lower() not in claimed
                         and d["id"] in listed), None)
            if best is None and len(top) == SUGGESTIONS:
                found = suggestions(title, free, {}, limit=1)
                best = found[0] if found else None
            row["suggestion"] = best
        out_videos.append(row)

    out_demos = []
    for uuid, d in by_uuid.items():
        why = None if d.get("id") in listed else demo_left_out.get(d.get("id"))
        if d.get("id") not in listed and why is None:
            continue
        row = demo_row(d)
        row["left_out"] = why
        # A Hub copy is a link the Hub acts on; a left-out video carrying
        # the uuid is listed beside it, marked.
        row["linked_by"] = [{"id": v["id"], "title": v.get("title"), "kind": _kind(v)}
                            for v in claimed.get(uuid, [])]
        row["left_out_links"] = [{"id": v["id"], "title": v.get("title"), "kind": _kind(v),
                                  "left_out": v["left_out"]}
                                 for v in everyone.get(uuid, []) if v.get("left_out")]
        out_demos.append(row)
    out_videos.sort(key=lambda r: (r["title"] or "").lower())
    out_demos.sort(key=lambda r: (r["title"] or "").lower())

    def tally(found: list[dict]) -> dict[str, int]:
        return {why: sum(1 for r in found if r["left_out"] == why) for why in LEFT_OUT}

    kept = [r for r in out_videos if not r["left_out"]]
    sp = [r for r in kept if r["kind"] != "Advanced Video Demo"]
    lists = [r for r in kept if r["kind"] == "Advanced Video Demo"]
    listed_demos = [r for r in out_demos if not r["left_out"]]
    return {
        "counts": {
            "videos": len(sp), "videos_linked": sum(1 for r in sp if r["consensus_uuid"]),
            "videos_gxc": sum(1 for r in sp if r["gxc"]),
            "videos_gxc_linked": sum(1 for r in sp if r["gxc"] and r["consensus_uuid"]),
            "videos_archived": sum(1 for r in sp if r["archived"]),
            "lists": len(lists), "lists_linked": sum(1 for r in lists if r["consensus_uuid"]),
            "demos": len(listed_demos),
            "demos_linked": sum(1 for r in listed_demos if r["linked_by"]),
            "problems": sum(1 for r in kept if r["problems"]),
            "videos_left_out": tally([r for r in out_videos if r["left_out"]]),
            "demos_left_out": tally([r for r in out_demos if r["left_out"]]),
        },
        "videos": out_videos,
        "demos": out_demos,
    }
