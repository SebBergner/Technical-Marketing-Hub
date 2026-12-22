"""An XDK's presenter view (2026-12-21).

The talk track of a kit (Bobcat XDP: a 30-minute script, 28 tiles, 31
pictures) links the clips it plays: `clips/Market_1.1.mp4`, or after
scripts/relink_docx.py the Hub's path link
`https://tmh.ptcxc.com/#/asset/bobcat-xdp/file?path=clips/Market_1.1.mp4`.
Opened in Word, each link is a new tab. The presenter view shows the script
in the Hub with a player beside it: a click on a clip link plays that clip
there (Liwei, 2026-12-21).

Why the Hub draws the script itself: SharePoint's Office viewer will not run
in another site's frame (detail.js, PREVIEWABLE_KINDS), and even if it did,
a click inside a frame from another origin never reaches the Hub. So the
.docx is converted to HTML here (mammoth: headings, paragraphs, tables,
pictures, links), cleaned to a short list of tags (`clean`), and each link
to a clip of the kit becomes a link the page can play.

Decisions (Liwei, 2026-12-21): XDKs only; opening the view is one
"preview" event of the script and playing its clips counts nothing more;
a clip stops on its last frame, no next clip and no loop.

The converted page and its pictures are cached under
mirror/private/presenter, keyed by the file's id, size and modified time:
rebuildable, like the thumbnails beside it, and a changed script makes a new
key at the next sync.
"""
from __future__ import annotations

import hashlib
import html
import json
import logging
import os
import posixpath
import re
from html.parser import HTMLParser
from urllib.parse import parse_qs, unquote, urlsplit

log = logging.getLogger(__name__)

_SUBDIR = ("private", "presenter")
#: The largest script converted. Bobcat's talk track is 2.8 MB.
MAX_BYTES = 40 * 1024 * 1024
#: Kinds of file the view opens: Word only (mammoth reads .docx).
EXTENSIONS = frozenset({"docx"})
#: Picture types served back; anything else in a .docx is dropped.
IMAGE_TYPES = frozenset({"image/png", "image/jpeg", "image/gif", "image/bmp", "image/webp"})


def is_script(resource) -> bool:
    return (getattr(resource, "extension", None) or "").lower() in EXTENSIONS


# ─────────────────────────────────────────────────────────── links → clips

def _path_of(href: str, asset_id: str, base_folder: str) -> str | None:
    """The path inside the kit a link points at, or None when it points
    elsewhere. Two spellings: a relative target (`clips/Market_1.1.mp4`,
    relative to the script's own folder) and the Hub's path link to this
    same kit (`.../#/asset/<id>/file?path=clips/...`)."""
    href = (href or "").strip()
    if not href or href.startswith("#"):
        return None
    parts = urlsplit(href)
    fragment = parts.fragment or ""
    hub = re.match(r"^/asset/([^/?]+)/file\?(.*)$", fragment)
    if hub:
        if unquote(hub.group(1)) != asset_id:
            return None
        path = (parse_qs(hub.group(2)).get("path") or [""])[0]
        return path.strip("/") or None
    if parts.scheme or parts.netloc or href.startswith("/"):
        return None
    joined = posixpath.normpath(posixpath.join(base_folder or "", unquote(parts.path)))
    return None if joined.startswith("..") else joined


def clip_index(resources) -> dict[str, object]:
    """The kit's videos by lower-case path below the kit folder."""
    out = {}
    for r in resources:
        if getattr(r, "item_id", None) and getattr(r, "kind", None) is not None \
                and getattr(r.kind, "value", r.kind) == "video":
            path = posixpath.join(r.subfolder or "", r.name) if r.subfolder else r.name
            out[path.lower()] = r
    return out


# ─────────────────────────────────────────────────────────── cleaning

#: Tags kept as they are. Anything else is dropped, its text kept.
_KEEP = frozenset({"p", "h1", "h2", "h3", "h4", "h5", "h6", "strong", "b", "em", "i", "u", "s",
                   "sub", "sup", "br", "ul", "ol", "li", "table", "thead", "tbody", "tr",
                   "td", "th", "a", "img"})
_VOID = frozenset({"br", "img"})
#: Dropped with everything inside them.
_SKIP = frozenset({"script", "style", "iframe", "object", "embed", "svg", "math", "template",
                   "title"})
_ANCHOR = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")


class _Cleaner(HTMLParser):
    """Rebuilds mammoth's output from a short list of tags and attributes.

    mammoth escapes text and writes few tags, but a .docx is a file anybody
    with edit rights on the folder can change, and its hyperlinks are free
    text (`javascript:` included): so nothing from it reaches the page that
    is not on this list. Links are the one attribute with meaning:

    * a clip of this kit  -> data-clip=<item id>, href = the clip's file link
    * a heading in the script (the table of contents) -> data-to=<id>, no href,
      so the Hub's own #/ router never sees it
    * http(s) elsewhere   -> kept, opens in a new tab
    * anything else       -> the link is dropped, its text kept
    """

    def __init__(self, link, image, keep=_KEEP):
        super().__init__(convert_charrefs=True)
        self.keep = keep
        self.out: list[str] = []
        self.open: list[str] = []          # what was written, to close in order
        self.skip = 0
        self.link, self.image = link, image

    def handle_starttag(self, tag, attrs):
        if tag in _SKIP:
            self.skip += 1
            return
        if self.skip or tag not in self.keep:
            return
        a = dict(attrs)
        attrs_out: list[tuple[str, str]] = []
        if tag == "a":
            made = self.link(a.get("href") or "")
            if made is None:
                if a.get("id") and _ANCHOR.match(a["id"]):
                    self.out.append(f'<span id="tt-{html.escape(a["id"])}"></span>')
                self.open.append("")       # a dropped <a>: nothing to close
                return
            attrs_out = made
            if a.get("id") and _ANCHOR.match(a["id"]):
                attrs_out.append(("id", "tt-" + a["id"]))
        elif tag == "img":
            src = self.image(a.get("src") or "")
            if src is None:
                return
            attrs_out = [("src", src), ("alt", (a.get("alt") or "")[:300]), ("loading", "lazy")]
        elif tag == "em" and (a.get("class") or "").split() == ["beat"]:
            # A stage direction in an interactive script ([tap ...]): drawn
            # as one (presenter_html; Liwei and Seb, 2026-12-22).
            attrs_out = [("class", "tt-beat")]
        elif tag in ("td", "th"):
            for name in ("colspan", "rowspan"):
                if (a.get(name) or "").isdigit():
                    attrs_out.append((name, a[name]))
        text = "".join(f' {k}="{html.escape(v, quote=True)}"' for k, v in attrs_out)
        self.out.append(f"<{tag}{text}>")
        if tag not in _VOID:
            self.open.append(tag)

    def handle_endtag(self, tag):
        if tag in _SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip or tag not in self.keep or tag in _VOID:
            return
        # Close back to the nearest open `tag`; a dropped <a> closes to nothing.
        for i in range(len(self.open) - 1, -1, -1):
            if self.open[i] == tag or (tag == "a" and self.open[i] == ""):
                for t in reversed(self.open[i:]):
                    if t:
                        self.out.append(f"</{t}>")
                del self.open[i:]
                return

    def handle_data(self, data):
        if not self.skip:
            self.out.append(html.escape(data, quote=False))

    def result(self) -> str:
        for t in reversed(self.open):
            if t:
                self.out.append(f"</{t}>")
        self.open = []
        return "".join(self.out)


def clean(raw_html: str, *, asset_id: str, base_folder: str, clips: dict,
          image_url) -> tuple[str, dict]:
    """(safe HTML, facts): facts counts the clip links, the distinct clips
    they play, and the paths that named no file of the kit."""
    facts = {"clip_links": 0, "clips": set(), "missing": []}

    def link(href: str):
        if href.startswith("#"):
            target = href[1:]
            if _ANCHOR.match(target):
                return [("data-to", "tt-" + target), ("role", "link"), ("tabindex", "0"),
                        ("class", "tt-anchor")]
            return None
        path = _path_of(href, asset_id, base_folder)
        if path is not None:
            r = clips.get(path.lower())
            if r is None:
                if path not in facts["missing"]:
                    facts["missing"].append(path)
                return None
            facts["clip_links"] += 1
            facts["clips"].add(r.item_id)
            return [("href", f"#/asset/{asset_id}/file/{r.item_id}"), ("class", "tt-clip"),
                    ("data-clip", r.item_id), ("data-name", r.name)]
        if re.match(r"^https?://", href, re.I):
            return [("href", href), ("target", "_blank"), ("rel", "noopener noreferrer")]
        return None

    cleaner = _Cleaner(link, image_url)
    cleaner.feed(raw_html)
    cleaner.close()
    out = cleaner.result()
    return out, {"clip_links": facts["clip_links"], "clips": len(facts["clips"]),
                 "missing": facts["missing"]}


# ─────────────────────────────────────────────────────────── conversion + cache

def cache_key(asset_id: str, resource) -> str:
    raw = "|".join(str(x) for x in (asset_id, resource.item_id, resource.size_bytes,
                                     resource.modified_at))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _folder(mirror_dir: str, key: str) -> str:
    return os.path.join(mirror_dir, *_SUBDIR, key)


def _write(path: str, data: bytes) -> None:
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def convert(docx: bytes) -> tuple[str, list[tuple[str, bytes]]]:
    """mammoth's HTML, with each picture replaced by `img:<n>` and its bytes
    returned beside it, so the page does not carry megabytes of base64."""
    import io
    import mammoth

    images: list[tuple[str, bytes]] = []

    def keep(image):
        kind = (image.content_type or "").lower()
        if kind not in IMAGE_TYPES:
            return {"src": ""}
        with image.open() as f:
            images.append((kind, f.read()))
        return {"src": f"img:{len(images) - 1}"}

    result = mammoth.convert_to_html(io.BytesIO(docx),
                                     convert_image=mammoth.images.img_element(keep))
    return result.value, images


def cached(mirror_dir: str, key: str) -> dict | None:
    path = os.path.join(_folder(mirror_dir, key), "page.json")
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def build(mirror_dir: str, key: str, docx: bytes, *, asset_id: str, item_id: str,
          base_folder: str, clips: dict) -> dict:
    """Convert, clean and cache one script; the cached page."""
    raw, images = convert(docx)
    prefix = f"/api/assets/{asset_id}/presenter/{item_id}/img/"

    def image_url(src: str):
        m = re.match(r"^img:(\d+)$", src)
        return prefix + m.group(1) if m and int(m.group(1)) < len(images) else None

    page_html, facts = clean(raw, asset_id=asset_id, base_folder=base_folder, clips=clips,
                             image_url=image_url)
    folder = _folder(mirror_dir, key)
    os.makedirs(folder, exist_ok=True)
    for n, (kind, data) in enumerate(images):
        _write(os.path.join(folder, f"img-{n}"), data)
    page = {"html": page_html, "images": [kind for kind, _ in images], **facts}
    _write(os.path.join(folder, "page.json"), json.dumps(page).encode("utf-8"))
    return page


def image(mirror_dir: str, key: str, n: int) -> tuple[str, bytes] | None:
    page = cached(mirror_dir, key)
    if page is None or not (0 <= n < len(page.get("images") or [])):
        return None
    try:
        with open(os.path.join(_folder(mirror_dir, key), f"img-{n}"), "rb") as f:
            return page["images"][n], f.read()
    except OSError:
        return None
