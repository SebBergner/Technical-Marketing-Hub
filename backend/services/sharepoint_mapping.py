"""Field logic shared by the xlsx importer and the live Graph sync.

Both paths must produce byte-identical assets from the same SharePoint content.
They started as one script; keeping the mapping here is what stops the seed and
the live catalogue drifting apart as the rules evolve.

Every rule below was derived by measuring the real Demo Catalog (452 assets,
9,166 items) rather than assumed — see docs/ARCHITECTURE.md section 2a.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from urllib.parse import urlparse

#: Demo Type -> our AssetType. The live catalogue holds only the first two
#: (measured 2026-09-28: 253 LDK, 205 VDK, no "Video"). "Video" is the choice
#: the Brightcove Gallery migration writes (HLR-B5); it maps onto the same
#: type as a Consensus video, so one Type filter covers both. Proven against
#: the Gallery_Brightcove test library, docs/brightcove-migration-plan.md §9.
#: "Experiential Demo Kit", the XDK (2026-12-18, services/xdk.py): Demo Catalog
#: folders only -- FOLDER_ONLY_TYPES keeps it out of the video libraries.
TYPE_MAP = {"Live Demo Kit": "ldk", "Virtual Demo Kit": "vdk", "Video": "video",
            "Experiential Demo Kit": "xdk",
            # Its first name (2026-12-18 to 12-21), until SharePoint's choice is renamed.
            "Enablement Kit": "xdk"}
FOLDER_ONLY_TYPES = frozenset({"xdk"})

LANG_MAP = {
    "English": "en",
    "Chinese (People’s Republic of China)": "zh",
    "Chinese (People's Republic of China)": "zh",
    "German (Germany)": "de",
    "French (France)": "fr",
    "Spanish (Spain)": "es",
    "Italian (Italy)": "it",
    "Japanese (Japan)": "ja",
    "Korean (Korea)": "ko",
}

VIDEO_EXT = {"mp4", "mov", "wmv", "avi", "m4v", "mkv", "webm"}
#: `md`: the `-xdp` Live Demo Kits carry their script as Markdown (2026-12-18).
DOC_EXT = {"docx", "doc", "pptx", "ppt", "pdf", "xlsx", "xls", "txt", "aspx", "md", "markdown"}
DATA_EXT = {"zip", "rar", "7z", "gz", "tar"}
IMAGE_EXT = {"png", "jpg", "jpeg", "gif", "bmp", "svg"}
CAD_EXT = {"creo", "xpr", "asm", "prt", "drw", "neu", "sec", "mcdx", "sdpc", "frm"}

#: Creo saves versioned files as `part.prt.1`, `asm.asm.2`. ~3,400 in the
#: catalogue, 42% of all files — a plain extension lookup misclassifies them.
CAD_VERSIONED = re.compile(r"\.(prt|asm|drw|neu|sec|frm|xpr)\.\d+$", re.I)

#: PTC's own naming carries the audience. 54% of the 1,204 catalogue videos are
#: marked one way or the other, and it is a property of the FILE, not the asset:
#: one kit routinely ships both a customer cut and a training cut.
CF_RE = re.compile(r"(customer[ _-]?facing|[_\- ]CF[_\- .]|[_\- ]CF$)", re.I)
INT_RE = re.compile(r"(internal[ _-]?only|[_\- ]training[_\- .]|[_\- ]training$)", re.I)

#: Applied only when the name states it outright. 137/452 do.
DEPTH_RULES = [
    (re.compile(r"quick overview", re.I), "Technical Overview"),
    (re.compile(r"\boverview\b", re.I), "Technical Overview"),
    (re.compile(r"what.s new", re.I), "Technical Overview"),
    (re.compile(r"\bwalkthrough\b", re.I), "Technical Walkthrough"),
    (re.compile(r"\bintroduction\b", re.I), "Technical Teaser"),
]

#: Kinds a person would pick from a list. CAD is counted but never listed;
#: everything else is listed, "other" included -- hiding an unrecognised
#: extension hid the `-xdp` kits' Markdown files behind a note that called
#: them CAD parts (Liwei, 2026-12-18).
BROWSABLE = {"video", "document", "dataset", "image", "other"}


def clean_text(value) -> str | None:
    if value in (None, ""):
        return None
    # Three product names use a FULL-WIDTH ampersand (U+FF06), which breaks
    # exact matching and renders wrong in the UI.
    text = str(value).replace("＆", "&").replace("\xa0", " ")
    return re.sub(r"[ \t]+", " ", text).strip() or None


def parse_lookup(value) -> list[str]:
    """SharePoint serialises lookup columns as `30;#Creo Parametric`.

    Graph returns the same column as a list of dicts, and the key depends on
    the column TYPE, which is not visible from the value alone:

        lookup            {"LookupValue": "Creo Parametric", "LookupId": 30}
        managed metadata  {"Label": "Creo Parametric", "TermGuid": "0f90..."}

    Measured on the live tenant 2026-08-26: Product is managed metadata, so
    reading only LookupValue yielded the raw dict and produced garbage
    products on every one of the 455 assets.

    A SINGLE-valued managed metadata column arrives as one bare dict rather
    than a list of them (measured 2026-09-28 on the Gallery_Brightcove test
    library, before its Product was switched to multi-valued). Unwrapped, it
    fell through to the string branch and stored "{'Label': ...}" as a
    product name.
    """
    if not value:
        return []
    if isinstance(value, dict):
        value = [value]
    if isinstance(value, list):
        raw = []
        for v in value:
            if isinstance(v, dict):
                raw.append(v.get("LookupValue") or v.get("Label") or v.get("Title") or "")
            else:
                raw.append(v)
    else:
        raw = re.findall(r"\d+;#([^;]+)", str(value)) or [str(value)]
    out: list[str] = []
    for item in raw:
        cleaned = clean_text(item)
        if cleaned and cleaned not in out:
            out.append(cleaned)
    return out


def parse_segment(value) -> tuple[str | None, list[str]]:
    """Segment mixes two delimiters in one column: `IoT,PLM` and `CAD;#SLM`."""
    if not value:
        return None, []
    # Split whether the delimiters are between list elements or inside one:
    # Graph returns Segment as a list, and a single element can still read
    # "CAD,IoT,PLM". Not splitting further put that whole string into the
    # facet list as if it were a segment of its own.
    raw = value if isinstance(value, list) else [value]
    parts = [clean_text(p) for v in raw
             for p in re.split(r";#|,", str(v if v is not None else ""))]
    parts = [p for p in parts if p]
    return (parts[0] if parts else None), parts


def parse_url(value) -> str | None:
    """A SharePoint hyperlink column is a dict, not a string.

    Graph returns `{"Url": "https://...", "Description": "/sites/..."}`, so
    passing it straight to clean_text yields a stringified dict. Measured on
    the live tenant 2026-08-26 against Preview Image URL.
    """
    if isinstance(value, dict):
        value = value.get("Url") or value.get("url") or ""
    return clean_text(value)


def absolutize_url(value, base_url: str | None) -> str | None:
    """Some SharePoint columns hold a site-relative path, not a full URL.

    Measured 2026-09-09 on the `Image` column used for CAD Model thumbnails:
    every value seen is a plain string like
    `/sites/EXT-TDD/SiteAssets/CAD Model/Adirondack Chair.png` -- never the
    `{"Url": ...}` dict shape `parse_url()` handles, and never absolute.
    Handed straight to an `<img src>` this resolves against whatever origin
    is currently serving the page (localhost while developing, the Azure app
    once deployed) rather than SharePoint, and 404s every time. `base_url` is
    `settings.graph_site_url` -- only its scheme and host are used.
    """
    text = parse_url(value)
    if not text or text.startswith(("http://", "https://")) or not base_url:
        return text
    parsed = urlparse(base_url if "://" in base_url else f"https://{base_url}")
    return f"{parsed.scheme}://{parsed.netloc}{text}"


def parse_language(value) -> str:
    return LANG_MAP.get(str(value or "").strip(), "en")


def content_depth(name: str) -> str | None:
    return next((d for rx, d in DEPTH_RULES if rx.search(name or "")), None)


def slugify(text: str, taken: set[str]) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", (clean_text(text) or "").lower())
    base = base.strip("-")[:70].rstrip("-") or "asset"
    slug, n = base, 2
    while slug in taken:
        slug, n = f"{base}-{n}", n + 1
    taken.add(slug)
    return slug


def display_title(name: str) -> str:
    """The SharePoint name as-is, only normalising characters.

    An earlier version stripped the `v.N` suffix and a trailing LDK/VDK as
    noise. Measured against the real catalogue that collapsed 126 assets (28%)
    onto 60 duplicate titles — five distinct kits all became "Navigate
    Overview". The version and the format are what distinguish them, and they
    are what the team searches by.
    """
    return clean_text(name) or ""


def classify(filename: str) -> tuple[str, str | None]:
    if match := CAD_VERSIONED.search(filename):
        return "cad", match.group(1).lower()
    match = re.search(r"\.([A-Za-z0-9]{1,6})$", filename)
    ext = match.group(1).lower() if match else None
    if ext is None:
        return "other", None
    if ext in VIDEO_EXT:
        return "video", ext
    if ext in DOC_EXT:
        return "document", ext
    if ext in DATA_EXT:
        return "dataset", ext
    if ext in IMAGE_EXT:
        return "image", ext
    if ext in CAD_EXT or ext.isdigit():
        return "cad", ext
    return "other", ext


def audience_of(filename: str) -> str:
    stem = re.sub(r"\.[A-Za-z0-9]{1,6}$", "", filename)
    if CF_RE.search(stem):
        return "customer_facing"
    if INT_RE.search(stem):
        return "internal"
    return "unknown"


def audio_of(filename: str) -> bool | None:
    low = filename.lower()
    if "no audio" in low:
        return False
    if "with audio" in low:
        return True
    return None


def pick_main_video(videos: list[dict]) -> str | None:
    """The video ticked PreviewVideo in SharePoint; else one video, or exactly
    one Customer Facing. Otherwise leave it to a human.

    PreviewVideo (a Yes/No column on files, Liwei 2026-10-15) is a person's
    choice and wins over any name rule. SharePoint cannot stop two being
    ticked; then the most recently changed one counts (sync reports it).

    The name rules cover 281 of the 396 assets that have any video. Guessing
    at the other 122 is how false confidence gets shipped.
    """
    ticked = [v for v in videos if v.get("preview")]
    if ticked:
        return max(ticked, key=lambda v: (str(v.get("modified_at") or ""), v["name"]))["name"]
    if len(videos) == 1:
        return videos[0]["name"]
    customer_facing = [v for v in videos if v["audience"] == "customer_facing"]
    return customer_facing[0]["name"] if len(customer_facing) == 1 else None


def build_resource(filename: str, subfolder: str | None = None,
                   item: dict | None = None) -> dict:
    """One resource row, plus whatever the driveItem already told us.

    `item` is optional so the many tests that build a resource from a name
    alone keep working. When it is present, size and the video facet come along
    free — Graph returns both in the children listing the sync already makes.
    """
    kind, ext = classify(filename)
    row = {
        "name": filename,
        "kind": kind,
        "audience": audience_of(filename),
        "subfolder": subfolder or None,
        "extension": ext,
        "has_audio": audio_of(filename),
    }
    if not item:
        return row

    if isinstance(item.get("size"), int):
        row["size_bytes"] = item["size"]

    if item.get("id"):
        row["item_id"] = item["id"]
    # Marked by the sync from the PreviewVideo column (preview_item_ids).
    if item.get("hub_preview"):
        row["preview"] = True
    # ...and from HubThumbnail (B5): the picture the demo's card shows.
    if item.get("hub_thumbnail"):
        row["hub_thumbnail"] = True
        row["web_url"] = item.get("webUrl")

    if item.get("createdDateTime"):
        row["created_at"] = as_date(item["createdDateTime"])
    if item.get("lastModifiedDateTime"):
        row["modified_at"] = as_date(item["lastModifiedDateTime"])
    creator = ((item.get("createdBy") or {}).get("user") or {}).get("displayName")
    if creator:
        row["created_by"] = creator
    modifier = ((item.get("lastModifiedBy") or {}).get("user") or {}).get("displayName")
    if modifier:
        row["modified_by"] = modifier

    video = item.get("video") or {}
    if isinstance(video, dict):
        # Graph reports duration in milliseconds; everything else here is
        # seconds, and mixing the two silently is how a 7-minute video becomes
        # a 466,000-second one.
        millis = video.get("duration")
        if isinstance(millis, (int, float)) and millis > 0:
            row["duration_seconds"] = int(round(millis / 1000))
        for key in ("width", "height"):
            if isinstance(video.get(key), int):
                row[key] = video[key]
    return row


def apply_chosen_thumbnail(asset: dict) -> None:
    """The picture someone chose for the card (HubThumbnail, B5,
    2026-10-26) beats every other: a story page's image, a Brightcove
    poster, the generated cover. thumbnail_chosen tells the demo-page merge
    not to replace it."""
    chosen = next((r for r in asset.get("resources") or []
                   if r.get("hub_thumbnail") and r.get("web_url")), None)
    if chosen:
        asset["thumbnail_url"] = chosen["web_url"]
        asset["thumbnail_chosen"] = True


def content_date(asset: dict) -> date | None:
    """When a kit's content was last made, from its files (2026-10-14).

    A kit folder's own dates are no use: 545 of 745 Demo Catalog folders
    read 2024-03-25, 2024-05-21 or 2024-05-22 -- the days the library was
    moved -- while the files inside kept their own dates, back to 2018
    (measured 2026-10-14). So: the main video's last modification, which is
    what a viewer sees; with no main video, the newest file in the kit.
    None when no file carries a date. Call after derive_video_facts, which
    picks the main video. OriginalPublishDate, where a folder states one,
    still wins (the caller checks it first).
    """
    resources = asset.get("resources") or []
    main = asset.get("main_video")
    if main:
        for r in resources:
            if r.get("name") == main and r.get("modified_at"):
                return as_date(r["modified_at"])
    dates = [as_date(r["modified_at"]) for r in resources if r.get("modified_at")]
    dates = [d for d in dates if d]
    return max(dates) if dates else None


#: Accounts that create files without being anyone's author: the migration's
#: app identity, mostly (every Demo Video file, measured 2026-10-14).
_NOT_A_PERSON = {"sharepoint app", "system account", "sharepoint system"}


def content_creator(asset: dict) -> str | None:
    """Who made a kit (Liwei, 2026-10-14: "the SharePoint file creator is the
    demo's owner and creator"). The main video's creator; with no main video,
    whoever created most of the kit's files. None when only system accounts
    did -- the folder's OwnedBy column names a team, not a person.
    """
    resources = asset.get("resources") or []

    def person(r: dict) -> str | None:
        name = (r.get("created_by") or "").strip()
        return name if name and name.lower() not in _NOT_A_PERSON else None

    main = asset.get("main_video")
    if main:
        for r in resources:
            if r.get("name") == main and person(r):
                return person(r)
    counts: dict[str, int] = {}
    for r in resources:
        if person(r):
            counts[person(r)] = counts.get(person(r), 0) + 1
    return max(counts, key=lambda k: (counts[k], k)) if counts else None


def derive_video_facts(asset: dict) -> None:
    """Fill resource counts, main_video, customer_facing and audio in place.

    Split resources into 'counted' and 'listed': CAD is 42% of the catalogue
    and nobody picks a `part.prt.1` from a list, so it is counted only. Every
    other file is listed.
    Every derived value comes from what the filenames actually state.
    """
    import collections

    all_resources = asset.get("resources") or []
    asset["resource_counts"] = dict(collections.Counter(r["kind"] for r in all_resources))
    asset["resources"] = [r for r in all_resources if r["kind"] in BROWSABLE]

    videos = [r for r in asset["resources"] if r["kind"] == "video"]


    asset["resource_count"] = len(all_resources)
    asset["video_count"] = len(videos)
    asset["main_video"] = pick_main_video(videos)

    # Serge, in the review: "I would want to see it right there in the tile.
    # I don't want to go even to the detail page. I want to see, is it a
    # 30-second video." SharePoint held nothing, and Graph had it all along --
    # the `video` facet arrives with every file listing.
    #
    # Taken from the MAIN video only. Summing a folder's videos would report a
    # total runtime as though it were one clip, and picking the longest would be
    # a guess dressed as a fact; pick_main_video already declines to choose
    # where a human should.
    if asset.get("main_video"):
        main = next((v for v in videos if v["name"] == asset["main_video"]), None)
        if main and main.get("duration_seconds"):
            asset["duration_seconds"] = main["duration_seconds"]

    if videos:
        if any(v["audience"] == "customer_facing" for v in videos):
            asset["customer_facing"] = True
        elif all(v["audience"] == "internal" for v in videos):
            asset["customer_facing"] = False

    stated = [v["has_audio"] for v in videos if v["has_audio"] is not None]
    if stated:
        asset["has_narrated_audio"] = any(stated)


def as_bool(value) -> bool | None:
    """A SharePoint Yes/No column as True/False, or None when nobody set it.

    Graph returns real booleans; the xlsx export says "Yes"/"No". Anything
    else is treated as unset rather than guessed at.
    """
    if isinstance(value, bool):
        return value
    text = (clean_text(value) or "").lower()
    return {"yes": True, "true": True, "1": True,
            "no": False, "false": False, "0": False}.get(text)


def apply_stated_flags(asset: dict, customer_facing: bool | None,
                       has_audio: bool | None) -> None:
    """Let the folder's own Yes/No columns overrule the filename inference.

    Run AFTER derive_video_facts. A person (or the Gallery migration) who
    sets Customer Facing has said something explicit, and the filename rule
    is only a guess -- one that defaults to customer-facing when a name says
    nothing, which would show GXC internal-only videos as customer-facing
    (HLR-A9). Unset columns change nothing: measured 2026-09-28, both
    columns are empty on all 457 demo assets in the Demo Catalog, so today's
    catalogue is unaffected.
    """
    if customer_facing is not None:
        asset["customer_facing"] = customer_facing
    if has_audio is not None:
        asset["has_narrated_audio"] = has_audio


def mark_assumed(asset: dict, customer_facing: bool | None, has_audio: bool | None,
                 language_stated: bool) -> None:
    """Which of the values shown are the Hub's own inference, not a column
    someone filled (Liwei, 2026-10-28): Customer facing and Narrated audio
    from the file names (or the customer-facing default), Language as
    English. The Details card says "assumed"; the editor leaves them blank."""
    assumed = []
    if customer_facing is None and asset.get("customer_facing") is not None:
        assumed.append("customer_facing")
    if has_audio is None and asset.get("has_narrated_audio") is not None:
        assumed.append("has_narrated_audio")
    if not language_stated:
        assumed.append("language")
    asset["assumed"] = assumed


def blank_asset(asset_id: str, title: str, asset_type: str = "ldk") -> dict:
    return {
        "id": asset_id, "type": asset_type, "title": display_title(title),
        "description": None, "products": [], "funnel_stage": None,
        "content_depth": None, "language": "en", "segment": None, "segments": [], "industry": None,
        "value_drivers": [], "customer_facing": True, "has_narrated_audio": None,
        "named_customer": None, "uploaded_at": None, "duration_seconds": None,
        "thumbnail_url": None, "source_item_id": None, "brightcove_id": None,
        "consensus_uuid": None, "web_url": None, "rails": [], "is_editor_pick": False,
        "value_roadmap": None,
        "stats": {"views": 0, "downloads": 0, "launches": 0, "shares": 0},
        "resources": [], "main_video": None, "resource_count": 0, "video_count": 0,
        "resource_counts": {},
    }


def as_date(value) -> str | None:
    """Normalise whatever SharePoint or Graph hands back to YYYY-MM-DD."""
    if not value:
        return None
    if isinstance(value, (date, datetime)):
        return value.date().isoformat() if isinstance(value, datetime) else value.isoformat()
    text = str(value)
    return text[:10] if len(text) >= 10 else None
