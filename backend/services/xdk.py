"""XDKs, Experiential Demo Kits: a presenter's companion to a demo (2026-12-18).

First called "Enablement Kit"; renamed XDK on 2026-12-21 to match LDK and VDK
(XDP is the Experiential Demo Platform), before it reached staging.

Asked for by Serge and Sebastian on 2026-12-17; design and decisions in
docs/enablement-kit-design-2026-12-18.md. The first one is Bobcat XDP: the
recordings that teach a presenter the Bobcat IPL demo on the XDP stations,
the talk track, the clips the talk track plays, and a link that launches the
interactive app on XDP Hub.

What sets a kit apart from an LDK or a VDK:

* **PTC staff only.** A kit does not exist for anyone without "Access PTC
  Only content" -- no card, no search hit, no related tile, a 404 by link --
  the way GXC videos do not exist outside the GXC group. Partners never hold
  that permission (access.permissions_of). Its launch link can carry an
  access token, which is why "PTC Only" as it stands (listed, files locked)
  is not enough. Every kit is PTC Only and not customer facing, whatever its
  SharePoint columns say.
* **Behind a switch while it is new.** `SWITCH` in owned/hub_settings.json,
  off unless turned on. Each environment keeps its own owned/ (staging's and
  production's shares are separate and do not cross a swap), so the code can
  go out with everything else and production shows nothing until an
  administrator turns it on there. While off, administrators (View Admin)
  and the people who can make kits (Create new demo; Liwei, 2026-12-30)
  still see them, marked as a preview.
* **It belongs to a demo.** `for_demos` names the demos it is the
  enablement for; their pages show it to whoever may see it.
* **It can launch an app.** `launch_url`, optional, https only. The button
  goes through /api/assets/{id}/launch, which counts the launch.

Where it lives: a Demo Catalog folder whose Demo Type is "Experiential Demo Kit"
(sharepoint_mapping.TYPE_MAP), so upload, sync, preview, playback, metadata
edits and archive are an LDK's. The launch link and the demos it belongs to
are the Hub's own, in owned/xdks.json (`FILE`):

    {"<kit id>": {"launch_url": "https://...", "for_demos": ["<demo id>", ...],
                  "by": "user:...", "at": "2026-12-18T10:00:00"}}

A kit's id is its folder's name, as for any Demo Catalog kit: renaming the
folder gives a new id, and the entry here has to be set again on the new one.

Made on the upload page (2026-12-30, docs/xdk-upload-design-2026-12-30.md):
each part has its place in the folder (`check_files`), and the launch link
and demos given there are kept under the folder's id (`folder_key`) until
the kit has an id of its own and someone edits them. The link is never in
the upload's record, which other people can read.
"""
from __future__ import annotations

from urllib.parse import urlsplit

KIT_TYPE = "xdk"
#: owned/<FILE>.json
FILE = "xdks"
#: The Admin switch in owned/hub_settings.json. Off by default.
SWITCH = "show_xdks"
#: The launch button's words for an XDP Hub app; any other host reads "Launch app".
XDP_HOSTS = frozenset({"xdp-hub.ptcxc.com"})
MAX_URL = 2000
#: A kit is for at most this many demos -- a sanity bound, not a rule anyone asked for.
MAX_DEMOS = 20

#: Where each part of a kit goes (the design's section 15). Everything else
#: sits at the top of the folder.
CLIPS, APP, SCRIPT = "clips", "app", "Interactive script (HTML)"
#: The picture's name, as the Details card gives it (metadata_edit).
THUMBNAIL_NAME = "Hub thumbnail"
THUMBNAIL_EXT = ("jpg", "jpeg", "png", "webp")
MAX_THUMBNAIL = 5 * 1024 * 1024


def may_see(can_internal: bool, can_preview: bool, switched_on: bool) -> bool:
    """Whether kits exist for a person: PTC Only access, and either the
    switch is on or they see kits as a preview: they administer the Hub, or
    may create demos (so can open the kit they made; Liwei, 2026-12-30)."""
    return bool(can_internal and (switched_on or can_preview))


# ───────────────────────────────────────────────────── making one (upload)
def _ext(path: str) -> str:
    name = path.rsplit("/", 1)[-1]
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def check_files(files: list[dict], thumbnail: str | None) -> list[str]:
    """What is wrong with where a new kit's files would go, in words for the
    person uploading. The page puts each part in its place; this holds for
    API uploads too."""
    problems, scripts = [], 0
    for f in files:
        path = f["path"]
        folder = path.split("/")[0] if "/" in path else None
        if folder is None or folder == APP:
            continue
        if folder == CLIPS:
            if _ext(path) != "mp4":
                problems.append(f"{path}: a clip is an .mp4 file.")
        elif folder == SCRIPT:
            scripts += 1
            if _ext(path) != "zip" or path.count("/") > 1:
                problems.append(f"{path}: the interactive script is one .zip file.")
        else:
            problems.append(f"{path}: an XDK's files go to the top of its folder, {CLIPS}/, "
                            f"{APP}/ or {SCRIPT}/.")
    if scripts > 1:
        problems.append("Only one interactive script (.zip) per kit.")
    if thumbnail:
        chosen = next((f for f in files if f["path"] == thumbnail), None)
        if chosen is None or "/" in thumbnail or _ext(thumbnail) not in THUMBNAIL_EXT:
            problems.append("The thumbnail is a JPG, PNG or WebP picture at the top of the kit.")
        elif chosen["size"] > MAX_THUMBNAIL:
            problems.append("The thumbnail is at most 5 MB.")
    return problems


def at_top(files: list[dict]) -> list[dict]:
    """The files at the top of a kit: where its long videos are, one of which
    previews it. A clip never does."""
    return [f for f in files if "/" not in f["path"]]


def layout() -> dict:
    """The places and the limits, for the upload page."""
    from backend.services import presenter_html, presenter_view
    return {"clips": CLIPS, "app": APP, "script": SCRIPT, "thumbnail": THUMBNAIL_NAME,
            "thumbnail_ext": list(THUMBNAIL_EXT), "max_thumbnail": MAX_THUMBNAIL,
            "max_script_zip": presenter_html.MAX_BYTES, "max_script_word": presenter_view.MAX_BYTES,
            "max_demos": MAX_DEMOS}


def clean_demos(repo, ids: list[str] | None) -> list[str]:
    """The demos a kit is for, checked against what this person can see."""
    demos = list(dict.fromkeys(d.strip() for d in ids or [] if d and d.strip()))
    if len(demos) > MAX_DEMOS:
        raise ValueError(f"A kit can be for at most {MAX_DEMOS} demos.")
    for demo_id in demos:
        demo = repo.get(demo_id)
        if demo is None:
            raise ValueError(f"no demo with id '{demo_id}'")
        if demo.type.value == KIT_TYPE:
            raise ValueError("A kit cannot be for another kit.")
    return demos


def folder_key(folder_id: str) -> str:
    """The entry of a kit made on the upload page, before it has an id."""
    return "folder:" + folder_id


def entry(state: dict, row: dict) -> dict:
    """A kit's launch link and demos: as edited, else as given at upload."""
    return (state.get(row["id"])
            or state.get(folder_key(row.get("source_item_id") or "")) or {})


def clean_url(value: str | None) -> str | None:
    """The launch link as stored: None for none, else an https address.

    Raises ValueError with words for the person who typed it."""
    text = (value or "").strip()
    if not text:
        return None
    if len(text) > MAX_URL:
        raise ValueError(f"The launch link is longer than {MAX_URL} characters.")
    if any(c.isspace() for c in text):
        raise ValueError("The launch link cannot contain spaces.")
    parts = urlsplit(text)
    if parts.scheme.lower() != "https" or not parts.hostname:
        raise ValueError("The launch link must be an https:// address.")
    return text


def launch_label(url: str | None) -> str | None:
    if not url:
        return None
    host = (urlsplit(url).hostname or "").lower()
    return "Launch on XDP Hub" if host in XDP_HOSTS else "Launch app"


def apply(rows: list[dict], state: dict) -> list[dict]:
    """The catalogue with every kit PTC Only and not customer facing, its
    launch link and demos from `state`, and each demo naming the kits that
    are for it (`xdks`, ids; who may see them is decided when a
    page is answered)."""
    if not any(r.get("type") == KIT_TYPE for r in rows):
        return rows
    state = state or {}
    entries = {r["id"]: entry(state, r) for r in rows if r.get("type") == KIT_TYPE}
    kits = set(entries)
    for_demo: dict[str, list[str]] = {}
    for kit_id in sorted(kits):
        for demo_id in entries[kit_id].get("for_demos") or []:
            if demo_id not in kits:
                for_demo.setdefault(demo_id, []).append(kit_id)
    out = []
    for r in rows:
        if r.get("type") == KIT_TYPE:
            own = entries[r["id"]]
            r = {**r, "internal": True,
                 "internal_source": r.get("internal_source") or "hub",
                 "customer_facing": False,
                 "customer_facing_stated_yes": (r.get("customer_facing_stated_yes")
                                                or r.get("customer_facing", True) is not False),
                 "launch_url": own.get("launch_url"),
                 "for_demos": [d for d in own.get("for_demos") or [] if d not in kits]}
        elif r["id"] in for_demo:
            r = {**r, "xdks": for_demo[r["id"]]}
        out.append(r)
    return out


def links(ids: list[str], by_id: dict[str, dict], *, with_launch: bool = False) -> list[dict]:
    """The named assets that exist for this reader, as small links for a page.
    `by_id`: the catalogue as the reader sees it."""
    out = []
    for i in ids or []:
        r = by_id.get(i)
        if r is None or r.get("archived"):
            continue
        link = {"asset_id": i, "title": r.get("title") or i, "type": r.get("type")}
        if with_launch:
            link["launch_label"] = launch_label(r.get("launch_url"))
        out.append(link)
    return out
