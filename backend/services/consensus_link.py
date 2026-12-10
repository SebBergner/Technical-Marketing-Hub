"""A SharePoint video linked to its Consensus demo (Liwei / Elio, 2026-11-29).

From now on a video is uploaded to SharePoint and the Hub shows that copy;
the same recording may also be a demo in Consensus. A person says which one
by filling the video folder's ConsensusUUID column -- on the Hub, from the
video's page (routers/assets.py, PUT .../consensus-link), which writes the
column. Matching by title or length was measured and is not reliable enough
to do on its own (docs/consensus-migration-notes.md; inventory 2026-10-09:
~7 coincidental SharePoint videos within 2 s of a Consensus one), so the
matcher only suggests (`suggestions`) and a person chooses.

Once linked (`link`; Liwei / Elio, 2026-12-01,
docs/consensus-playlist-links-plan-2026-12-01.md):

* the link names a recording: a playlist chapter's video uuid, or a single
  demo's uuid (read as its one video). Consensus says which videos each demo
  holds (`consensus_videos`, from V1's reports call, consensus_sync.videos_of);
* a Consensus demo leaves the catalogue only when every video in it is
  linked -- a single demo at once, a playlist with its last chapter. Until
  then it stays, with its progress (`sharepoint_progress`);
* the same video uploaded to Consensus again on its own -- a single demo
  named after the chapter, or "<playlist> <chapter>", and as long within a
  second, in the same language -- is stood for too and leaves with it
  ("version"). The same name with another length is never taken: it may be another video (PTC
  Ignition, measured 2026-12-01) or a newer cut, which Admin flags;
* a hidden demo's old Hub link opens the video that stands for it -- for a
  playlist, the one linked to its first chapter (`stands_for`,
  json_repo.renamed_to);
* the SharePoint video's page offers its Consensus demos (`consensus_demos`,
  newest first), and Create DemoBoard works from the newest one's uuid.

A demo whose videos no sync has read yet behaves as before 2026-12-01: a
link by its uuid takes it out whole.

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


#: Within this many seconds two lengths are the same video uploaded again
#: (all 16 PTC NEXT Fall 2026 chapters matched their files to 0.5 s).
SAME_LENGTH = 1.0


def _norm(text: str | None) -> str:
    """Case and punctuation ignored: how a re-upload's title is compared."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).split())


def _uuid(record: dict) -> str:
    return (record.get("consensus_uuid") or "").lower()


def _known(demo: dict) -> bool:
    """The last sync read this demo's videos (consensus_sync.videos_of)."""
    return bool(demo.get("consensus_kind"))


def _videos(demo: dict) -> list[dict]:
    return demo.get("consensus_videos") or []


class Index:
    """The Consensus demos, looked up by demo uuid, by video uuid, and --
    for the same video uploaded again -- by a single demo's title."""

    def __init__(self, demos: list[dict]):
        self.demos = [d for d in demos if d.get("source", "consensus") == "consensus"]
        self.by_uuid = {_uuid(d): d for d in self.demos if _uuid(d)}
        self.by_video: dict[str, list[tuple[dict, int]]] = {}
        self.singles: dict[str, list[dict]] = {}
        for d in self.demos:
            for v in _videos(d):
                if v.get("uuid"):
                    self.by_video.setdefault(v["uuid"], []).append((d, v["position"]))
            if d.get("consensus_kind") == "single" and _videos(d) and _videos(d)[0].get("uuid"):
                self.singles.setdefault(_norm(d.get("title")), []).append(d)

    def recording(self, uuid: str | None) -> str:
        """The video a stored uuid names: a single demo's uuid is its video."""
        uuid = (uuid or "").lower()
        d = self.by_uuid.get(uuid)
        if d is not None and d.get("consensus_kind") == "single":
            first = (_videos(d) or [{}])[0].get("uuid")
            return first or uuid
        return uuid


def is_playlist(demo: dict) -> bool:
    """Known to hold something other than one video: a link must name one
    of its videos, not the demo."""
    return _known(demo) and demo.get("consensus_kind") != "single"


def covers(record: dict, ix: Index) -> tuple[list[tuple[dict, int | None, str]], list[str],
                                              list[dict]]:
    """What one linked Hub video stands for: [(demo, position, how)] --
    position None for the whole demo, how "chapter", "demo" or "version";
    its problems ("playlist": a playlist's own uuid, which names no chapter);
    and the single demos with its name but another length (`differs`)."""
    uuid = _uuid(record)
    found: list[tuple[dict, int | None, str]] = []
    problems: list[str] = []
    if not uuid:
        return found, problems, []
    if record.get("source") == "hub":
        # An Advanced Video Demo stands for a whole Consensus playlist (A6).
        d = ix.by_uuid.get(uuid)
        return ([(d, None, "demo")] if d is not None else []), problems, []
    if uuid in ix.by_video:
        for d, position in ix.by_video[uuid]:
            found.append((d, position,
                          "chapter" if d.get("consensus_kind") == "standard" else "demo"))
    elif uuid in ix.by_uuid:
        d = ix.by_uuid[uuid]
        if not _known(d):
            found.append((d, None, "demo"))          # as before 2026-12-01
        elif d.get("consensus_kind") == "single":
            found.append((d, 1, "demo"))
        else:
            problems.append("playlist")
    differs: list[dict] = []
    taken = {d.get("id") for d, _, _ in found}
    length = record.get("duration_seconds")
    for d, position, _ in list(found):
        videos = _videos(d)
        if not videos:
            continue
        video = videos[(position or 1) - 1]
        if not video.get("name"):
            continue
        names = [_norm(video["name"])]
        if d.get("consensus_kind") == "standard":
            names.append(_norm(f"{d.get('title') or ''} {video['name']}"))
        ref = length if length is not None else video.get("seconds")
        language = record.get("language") or d.get("language") or "en"
        for name in names:
            for single in ix.singles.get(name, []):
                # Another language is another video: Consensus's language
                # versions keep the English chapter names and lengths
                # (Spring 2026 Spotlights, measured 2026-12-01).
                if single.get("id") in taken or (single.get("language") or "en") != language:
                    continue
                taken.add(single.get("id"))
                seconds = _videos(single)[0].get("seconds")
                if ref is not None and seconds is not None and abs(seconds - ref) <= SAME_LENGTH:
                    found.append((single, 1, "version"))
                else:
                    differs.append(single)
    return found, problems, differs


def _counts(record: dict) -> bool:
    """Hides what it stands for: a SharePoint video or an Advanced Video
    Demo, not GXC -- for anyone without GXC access the Consensus demo would
    simply vanish."""
    return _linker(record) and not record.get("gxc")


def _linker(record: dict) -> bool:
    return (record.get("type") == "video" and record.get("source") != "consensus"
            and bool(record.get("consensus_uuid")))


def coverage(linkers: list[dict], ix: Index) -> tuple[dict, dict, dict]:
    """Which Hub video covers which demo, and what that hides: `by_linker`
    {video id: covers()}, `chapters` {demo id: {position: video}} and
    `hidden` {demo id: the video its old link opens}."""
    by_linker: dict[str, tuple] = {}
    whole: dict[str, dict] = {}
    chapters: dict[str, dict[int, dict]] = {}
    for r in linkers:
        found = by_linker[r["id"]] = covers(r, ix)
        if not _counts(r):
            continue
        for d, position, _ in found[0]:
            if position is None:
                whole.setdefault(d["id"], r)
            else:
                chapters.setdefault(d["id"], {}).setdefault(position, r)
    hidden: dict[str, dict] = {}
    for d in ix.demos:
        if d.get("id") in whole:
            hidden[d["id"]] = whole[d["id"]]
            continue
        videos = _videos(d)
        done = chapters.get(d.get("id")) or {}
        if (videos and all(v.get("uuid") for v in videos)
                and all(v["position"] in done for v in videos)):
            hidden[d["id"]] = done[min(done)]
    return by_linker, chapters, hidden


def progress(demo: dict, done: dict[int, dict]) -> dict | None:
    """"3 of 5 videos on SharePoint", for a playlist partly linked."""
    videos = _videos(demo)
    if len(videos) < 2 or not done:
        return None
    return {"linked": sum(1 for v in videos if v["position"] in done),
            "total": len(videos),
            "chapters": [{"position": v["position"], "name": v.get("name"),
                          "seconds": v.get("seconds"),
                          "asset_id": (done.get(v["position"]) or {}).get("id"),
                          "asset_title": (done.get(v["position"]) or {}).get("title")}
                         for v in videos]}


def _entry(d: dict, position: int | None, how: str, hidden: bool) -> dict:
    many = len(_videos(d)) > 1
    return {"id": d["id"], "uuid": _uuid(d) or None, "title": d.get("title"),
            "internal_title": d.get("internal_title"), "url": d.get("web_url"),
            # "single" / "standard" / ...: picks the demo's page in Consensus
            # for Manage -> Source IDs (2026-12-10).
            "kind": d.get("consensus_kind"),
            "position": position if many else None, "of": len(_videos(d)) if many else None,
            "how": how, "hidden": hidden, "created_at": d.get("consensus_created_at")}


def link(rows: list[dict]) -> list[dict]:
    """The catalogue with every Consensus demo that is all on SharePoint
    taken out, those partly linked with their progress, and each linked
    video naming the demos it stands for, newest first."""
    linkers = [r for r in rows if _linker(r)]
    if not linkers:
        return rows
    ix = Index(rows)
    by_linker, chapters, hidden = coverage(linkers, ix)
    opens: dict[str, list[str]] = {}
    for demo_id, r in hidden.items():
        opens.setdefault(r["id"], []).append(demo_id)
    out = []
    for r in rows:
        if r.get("source") == "consensus":
            if r.get("id") in hidden:
                continue
            shown = progress(r, chapters.get(r.get("id")) or {})
            if shown:
                r = {**r, "sharepoint_progress": shown}
        elif r.get("id") in by_linker:
            entries = [_entry(d, position, how, d["id"] in hidden)
                       for d, position, how in by_linker[r["id"]][0]]
            # Newest first (a sort keeps the linked one ahead on a tie):
            # the DemoBoard and "Open in Consensus" use the first.
            entries.sort(key=lambda e: e["created_at"] or "", reverse=True)
            if entries:
                r = {**r, "consensus_demos": entries, "consensus_demo": {
                    k: entries[0][k] for k in ("id", "uuid", "title", "internal_title", "url", "kind")}}
            if r["id"] in opens:
                r = {**r, "stands_for": opens[r["id"]]}
        out.append(r)
    return out


def candidates(demos: list[dict], ix: Index | None = None) -> list[dict]:
    """What a video can be linked to (2026-12-01): each single demo -- and
    any demo whose videos are not read yet -- by its own uuid; each playlist
    chapter with a video by that video's uuid, titled "<playlist> › 3.
    <chapter>". Advanced and flow demos, and a playlist's own uuid, name no
    one video and are not offered. `recording` is the video each one is, so
    a link stored either way is found (Index.recording)."""
    ix = ix or Index(demos)
    out = []
    for d in demos:
        if d.get("source", "consensus") != "consensus" or not _uuid(d):
            continue
        kind = d.get("consensus_kind")
        videos = _videos(d)
        if not _known(d):
            out.append({**d, "recording": _uuid(d)})
        elif kind == "single":
            seconds = videos[0].get("seconds") if videos else None
            out.append({**d, "recording": ix.recording(_uuid(d)),
                        "duration_seconds": (round(seconds) if seconds is not None
                                             else d.get("duration_seconds"))})
        elif kind == "standard":
            for v in videos:
                if not v.get("uuid"):
                    continue
                out.append({**d, "consensus_uuid": v["uuid"], "recording": v["uuid"],
                            "demo_uuid": _uuid(d),
                            "title": f"{d.get('title') or ''} › {v['position']}. "
                                     f"{v.get('name') or ''}",
                            "match_title": f"{d.get('title') or ''} {v.get('name') or ''}",
                            "duration_seconds": (round(v["seconds"])
                                                 if v.get("seconds") is not None else None),
                            "chapter": {"position": v["position"], "of": len(videos),
                                        "name": v.get("name")}})
    return out


def demo_row(demo: dict, linked_to: str | None = None, score: float | None = None) -> dict:
    """A Consensus demo -- or a playlist's chapter -- as the link picker
    lists it."""
    return {"uuid": demo.get("consensus_uuid"), "id": demo.get("id"),
            "title": demo.get("title"), "internal_title": demo.get("internal_title"),
            "language": demo.get("language") or "en",
            "duration_seconds": demo.get("duration_seconds"),
            "url": demo.get("web_url"), "linked_to": linked_to,
            "chapter": demo.get("chapter"), "demo_uuid": demo.get("demo_uuid"),
            "score": None if score is None else round(score, 2)}


def _linked_to(d: dict, linked: dict[str, str]) -> str | None:
    return linked.get(d.get("recording") or (d.get("consensus_uuid") or "").lower())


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


def fit(title: str, other: str, part: str | None = None, sure: bool = False) -> float:
    """`score`, and for a playlist chapter (`part`, its name) most of a match
    when every word of the chapter's name is in this title: "PTC NEXT Fall
    2026 - Creo - AI Understands Engineering Context" is the chapter "AI
    Understands Engineering Context" of "Creo 2027 Demonstration Spotlight",
    which whole-title similarity ranks low (2026-12-01). A name of three
    words or more is enough; one of two only when `sure` -- the same length,
    or a link a person already made: "Codebeamer AI Search Assistant" holds
    every word of the chapter "AI Assistant" and is another video."""
    value = score(title, other)
    if _named_in(title, part, 2 if sure else 3):
        value = max(value, 0.9)
    return value


def _named_in(title: str, part: str | None, least: int = 2) -> bool:
    """Every word of a chapter's name, `least` words or more, is in the
    title. One word ("Introduction", "Overview") never says enough
    (2026-12-01: "Introduction to Chalk" ranked "Introduction to Codebeamer
    › 1. Introduction" first)."""
    if not part:
        return False
    theirs = _shape(part)[0]
    return len(theirs) >= max(2, least) and theirs <= _shape(title)[0]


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
                limit: int = SUGGESTIONS, seconds: float | None = None,
                language: str | None = None) -> list[dict]:
    """The Consensus demos (or chapters, `candidates`) whose titles are
    closest to this one, best first: suggestions for a person to check,
    never a link by themselves. Given the video's length, one as long within
    a second ranks higher -- length alone matched 660 unrelated pairs
    (2026-12-01), so it only adds to a title that is already close. Given
    its language, only demos in it are suggested: Consensus's language
    versions keep the English titles and lengths (a search still finds
    them)."""
    from backend.services.consensus_match import MATCH_THRESHOLD
    floor = MATCH_THRESHOLD * 0.8

    def same_length(d: dict) -> bool:
        other = d.get("duration_seconds")
        return seconds is not None and other is not None and abs(other - seconds) <= SAME_LENGTH

    scored = []
    for d in demos:
        if not d.get("consensus_uuid"):
            continue
        text = d.get("match_title") or d.get("title") or ""
        part = (d.get("chapter") or {}).get("name")
        sure = same_length(d)
        bonus = 0.25 if sure else 0.0
        if language and (d.get("language") or "en") != language:
            continue
        if not _could_reach(title, text, floor - bonus) and not _named_in(title, part,
                                                                       2 if sure else 3):
            continue
        value = fit(title, text, part, sure)
        if value + bonus >= floor:
            scored.append((min(1.0, value + bonus), d))
    scored.sort(key=lambda s: -s[0])
    return [demo_row(d, _linked_to(d, linked), value) for value, d in scored[:limit]]


def search(text: str, demos: list[dict], linked: dict[str, str], limit: int = 20) -> list[dict]:
    """Consensus demos (or chapters) whose title, internal title or uuid
    has every word; for a pasted uuid, the one it names -- a playlist's
    uuid finds its chapters."""
    found = UUID.search(text or "")
    if found:
        uuid = found.group(0).lower()
        return [demo_row(d, _linked_to(d, linked)) for d in demos
                if uuid in ((d.get("consensus_uuid") or "").lower(), d.get("demo_uuid"))]
    words = [w for w in re.findall(r"[a-z0-9-]+", (text or "").lower()) if w]
    if not words:
        return []
    out = []
    for d in demos:
        hay = " ".join(str(d.get(k) or "") for k in ("title", "internal_title",
                                                     "consensus_uuid", "demo_uuid")).lower()
        if all(w in hay for w in words):
            out.append(demo_row(d, _linked_to(d, linked)))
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


def _closest(title: str, demos: list[dict], seconds: float | None = None,
             language: str | None = None) -> list[dict]:
    if _CLOSEST["demos"] is not demos:
        _CLOSEST.update(demos=demos, top={})
    key = (title, seconds, language)
    top = _CLOSEST["top"].get(key)
    if top is None:
        top = _CLOSEST["top"][key] = suggestions(title, demos, {}, seconds=seconds,
                                                 language=language)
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


#: The candidates of the Consensus list last asked about, kept while it is
#: the same object, as `_CLOSEST` keeps its suggestions.
_CANDIDATES: dict = {"demos": None, "ix": None, "list": None}


def _candidates_of(demos: list[dict]) -> tuple[Index, list[dict]]:
    if _CANDIDATES["demos"] is not demos:
        ix = Index(demos)
        _CANDIDATES.update(demos=demos, ix=ix, list=candidates(demos, ix))
    return _CANDIDATES["ix"], _CANDIDATES["list"]


def _file_date(video: dict) -> str | None:
    """When the SharePoint video's file last changed: its main video's
    modified date, else its upload date. Consensus gives a demo's creation
    time only, no date per video (measured 2026-12-01)."""
    main = video.get("main_video")
    for r in video.get("resources") or []:
        if r.get("kind") == "video" and (r.get("name") == main or not main):
            found = r.get("modified_at") or r.get("created_at")
            if found:
                return str(found)[:10]
    return str(video["uploaded_at"])[:10] if video.get("uploaded_at") else None


def overview(rows: list[dict], demos: list[dict], listed: set[str] | None = None,
             left_out: list[dict] | None = None,
             demo_left_out: dict[str, str] | None = None) -> dict:
    """Every SharePoint video and Advanced Video Demo with its link, every
    Consensus demo with the Hub copies that link it -- chapter by chapter
    for a playlist -- and the counts.

    `rows` is the catalogue as the person sees it (demos all on SharePoint
    already taken out); `demos` every Consensus demo the last sync found
    (public, published, not archived in Consensus); `listed` the ids of
    those the Hub would list -- not a divested product, retired or hidden
    (Liwei, 2026-11-30: the progress counts only what can move). A link to
    one outside it still shows its demo; it is only left out of the Consensus
    side and the suggestions.

    Each link is checked -- nothing here changes one:

    * ``unknown``: no Consensus demo or chapter the Hub has carries that
      uuid (unpublished, private, mistyped, or a chapter since removed or
      its video replaced);
    * ``playlist``: a playlist's own uuid, which names none of its videos
      (2026-12-01): choose the chapter;
    * ``titles_differ``: the titles are further apart than any the picker
      suggests;
    * ``shared``: more than one video or list is the same recording (the Hub
      refuses that, but SharePoint's column can be typed into directly);
    * ``newer_in_consensus``: a single demo with this video's name but
      another length, made after the SharePoint file -- probably a newer
      cut: replace the SharePoint file (2026-12-01);
    * ``same_name_differs``: the same, made before it -- probably another
      video with the same name.

    A video also stands for the same video uploaded to Consensus again on
    its own (`versions`, services docstring). An unlinked video gets the
    closest Consensus demo or chapter nobody links yet as a suggestion, for
    a person to check -- never a link by itself.

    Left out, to be looked at (Liwei, 2026-11-30, "so nothing slips
    through"): `left_out` holds the SharePoint videos the catalogue drops,
    each with its ``left_out`` reason, and `demo_left_out` the reason for
    each Consensus demo outside `listed`. Both come back marked, never
    counted in the progress, never suggested; a left-out video's link is
    still checked, and one recording on a listed and a left-out video is
    ``shared``.
    """
    ix, offered = _candidates_of(demos)
    videos = [r for r in rows if r.get("type") == "video"
              and r.get("source") in ("sharepoint", "hub")
              and not str(r.get("id", "")).startswith("page-")]
    shown_ids = {v["id"] for v in videos}
    dropped = [v for v in (left_out or []) if v["id"] not in shown_ids]
    linkers = [v for v in videos + dropped if _uuid(v)]
    acting = [v for v in linkers if not v.get("left_out")]
    by_linker, chapters, hidden = coverage(acting, ix)
    for v in linkers:
        if v["id"] not in by_linker:
            by_linker[v["id"]] = covers(v, ix)
    # Every video carrying the same recording, for the `shared` check.
    everyone: dict[str, list[dict]] = {}
    for v in linkers:
        key = _uuid(v) if v.get("source") == "hub" else ix.recording(_uuid(v))
        everyone.setdefault(key, []).append(v)
    demo_left_out = demo_left_out or {}
    if listed is None:
        listed = {d.get("id") for d in ix.demos if d.get("id") not in demo_left_out}
    whole = {d_id for d_id, r in hidden.items()
             if not chapters.get(d_id)}               # taken out whole
    covered = {(d_id, p) for d_id, done in chapters.items() for p in done}
    free = [c for c in offered if c.get("id") in listed and c.get("id") not in whole
            and (c["id"], (c.get("chapter") or {}).get("position", 1)) not in covered]
    free_keys = {(c.get("id"), c.get("consensus_uuid")) for c in free}

    out_videos = []
    for v in videos + dropped:
        uuid = _uuid(v) or None
        row = {"id": v["id"], "title": v.get("title"), "kind": _kind(v),
               "gxc": bool(v.get("gxc")), "archived": bool(v.get("archived")),
               "duration_seconds": v.get("duration_seconds"),
               "consensus_uuid": uuid, "demo": None, "score": None,
               "problems": [], "suggestion": None, "left_out": v.get("left_out"),
               "versions": [], "differs": []}
        if uuid:
            found, problems, differs = by_linker[v["id"]]
            direct = next(((d, p) for d, p, how in found if how != "version"), None)
            if direct is not None:
                d, position = direct
                chapter = (_videos(d)[position - 1]
                           if position and len(_videos(d)) > 1 else None)
                text = f"{d.get('title') or ''} {chapter.get('name') or ''}" if chapter \
                    else d.get("title") or ""
                value = fit(v.get("title") or "", text,
                            chapter.get("name") if chapter else None, sure=True)
                row["demo"] = demo_row(d, score=value)
                if chapter:
                    row["demo"]["chapter"] = {"position": position, "of": len(_videos(d)),
                                              "name": chapter.get("name")}
                    row["demo"]["duration_seconds"] = chapter.get("seconds")
                row["demo"]["left_out"] = demo_left_out.get(d.get("id"))
                row["demo"]["hidden"] = d.get("id") in hidden
                row["score"] = round(value, 2)
                if _differs(value):
                    row["problems"].append("titles_differ")
            elif "playlist" in problems:
                row["problems"].append("playlist")
                row["demo"] = demo_row(ix.by_uuid[uuid])
            else:
                row["problems"].append("unknown")
            row["versions"] = [{**demo_row(d), "hidden": d.get("id") in hidden,
                                "created_at": d.get("consensus_created_at")}
                               for d, _, how in found if how == "version"]
            made = _file_date(v)
            for s in differs:
                created = (s.get("consensus_created_at") or "")[:10]
                newer = bool(created and made and created > made)
                row["differs"].append({**demo_row(s), "created_at": s.get("consensus_created_at"),
                                       "newer": newer})
                problem = "newer_in_consensus" if newer else "same_name_differs"
                if problem not in row["problems"]:
                    row["problems"].append(problem)
            key = uuid if v.get("source") == "hub" else ix.recording(uuid)
            if len(everyone[key]) > 1:
                row["problems"].append("shared")
                row["shared_with"] = [{"id": o["id"], "title": o.get("title"),
                                       "left_out": o.get("left_out")}
                                      for o in everyone[key] if o["id"] != v["id"]]
        elif v.get("source") == "sharepoint" and not v.get("left_out"):
            title = v.get("title") or ""
            seconds = v.get("duration_seconds")
            language = v.get("language") or "en"
            top = _closest(title, offered, seconds, language)
            best = next((d for d in top if (d["id"], d["uuid"]) in free_keys), None)
            if best is None and len(top) == SUGGESTIONS:
                found = suggestions(title, free, {}, limit=1, seconds=seconds, language=language)
                best = found[0] if found else None
            row["suggestion"] = best
        out_videos.append(row)

    out_demos = []
    for d in ix.demos:
        if not _uuid(d):
            continue
        why = None if d.get("id") in listed else demo_left_out.get(d.get("id"))
        if d.get("id") not in listed and why is None:
            continue
        row = demo_row(d)
        row["left_out"] = why
        row["consensus_kind"] = d.get("consensus_kind")
        row["complete"] = d.get("id") in hidden
        mine = [(v, p, how) for v in linkers for dd, p, how in by_linker[v["id"]][0]
                if dd.get("id") == d.get("id")]
        # A Hub copy is a link the Hub acts on; a left-out video carrying
        # it is listed beside it, marked.
        row["linked_by"] = [{"id": v["id"], "title": v.get("title"), "kind": _kind(v),
                             "position": p if len(_videos(d)) > 1 else None, "how": how}
                            for v, p, how in mine if not v.get("left_out")]
        row["left_out_links"] = [{"id": v["id"], "title": v.get("title"), "kind": _kind(v),
                                  "left_out": v["left_out"]}
                                 for v, _, _ in mine if v.get("left_out")]
        many = _videos(d) if len(_videos(d)) > 1 else []
        done = chapters.get(d.get("id")) or {}
        # A playlist one link covers whole (an Advanced Video Demo, or a
        # link from before its videos were read) has every chapter on the
        # Hub through it: counted linked, not "0 of 4" beside "complete"
        # (staging, 2026-12-02).
        whole_by = next(({"id": v["id"], "title": v.get("title")}
                         for v, p, how in mine
                         if p is None and how != "version" and not v.get("left_out")), None)

        def chapter_by(position: int) -> dict | None:
            if position in done:
                return {"id": done[position]["id"], "title": done[position].get("title")}
            return whole_by

        row["chapters"] = [{"position": c["position"], "name": c.get("name"),
                            "seconds": c.get("seconds"), "has_video": bool(c.get("uuid")),
                            "linked_by": chapter_by(c["position"])}
                           for c in many]
        out_demos.append(row)
    out_videos.sort(key=lambda r: (r["title"] or "").lower())
    out_demos.sort(key=lambda r: (r["title"] or "").lower())

    def tally(found: list[dict]) -> dict[str, int]:
        return {why: sum(1 for r in found if r["left_out"] == why) for why in LEFT_OUT}

    def recordings(r: dict) -> tuple[int, int]:
        if r["chapters"]:
            return len(r["chapters"]), sum(1 for c in r["chapters"] if c["linked_by"])
        return 1, int(bool(r["linked_by"]))

    kept = [r for r in out_videos if not r["left_out"]]
    sp = [r for r in kept if r["kind"] != "Advanced Video Demo"]
    lists = [r for r in kept if r["kind"] == "Advanced Video Demo"]
    listed_demos = [r for r in out_demos if not r["left_out"]]
    counted = [recordings(r) for r in listed_demos]
    return {
        "counts": {
            "videos": len(sp), "videos_linked": sum(1 for r in sp if r["consensus_uuid"]),
            "videos_gxc": sum(1 for r in sp if r["gxc"]),
            "videos_gxc_linked": sum(1 for r in sp if r["gxc"] and r["consensus_uuid"]),
            "videos_archived": sum(1 for r in sp if r["archived"]),
            "lists": len(lists), "lists_linked": sum(1 for r in lists if r["consensus_uuid"]),
            "demos": len(listed_demos),
            "demos_linked": sum(1 for r in listed_demos if r["linked_by"]),
            # By recording (2026-12-01): a playlist counts each chapter.
            "demos_complete": sum(1 for r in listed_demos if r["complete"]),
            "recordings": sum(t for t, _ in counted),
            "recordings_linked": sum(n for _, n in counted),
            "problems": sum(1 for r in kept if r["problems"]),
            "videos_left_out": tally([r for r in out_videos if r["left_out"]]),
            "demos_left_out": tally([r for r in out_demos if r["left_out"]]),
        },
        "videos": out_videos,
        "demos": out_demos,
    }
