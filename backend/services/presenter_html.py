"""An XDK's presenter view drawn from its interactive script (2026-12-22).

The Bobcat talk track also comes as a page of its own: a zip in the kit's
`Interactive script (HTML)/` folder holding `Bobcat_IPL_Talk_Track.html`
with `clips/`, `posters/`, `screens/` and `setup.png` beside it. The page
is a generator's output: an empty body, the whole script as one JSON block
(`<script type="application/json" id="data">`: sections, tiles, narration,
clips, products) and a script that draws it. The Word talk track
(Bobcat_IPL_Talk_Track.docx) was made from the same page.

Liwei and Seb (2026-12-22): where a kit has this page, the presenter view is
drawn from it rather than from the Word file, one conversion fewer for the
people who make kits; the Word file stays in the kit for people to download.
Where the zip holds no such block (another generator, a hand-made page) the
view falls back to the kit's Word script. Spectrum's other five XDP kits are
expected to come from the same generator.

Its own script never runs in the Hub. The JSON is read here and the page is
written by the Hub: every field escaped, the narration's few inline tags
(`<em class="beat">[tap ...]</em>`, a stage direction) kept from a short
list by presenter_view's cleaner. Each clip is matched to the kit's own
`clips/<file>.mp4`, which plays in the view's player like a Word script's
clip link; the stills (posters, station photos, the stand layout) are taken
from the zip and cached beside the page, like a Word script's pictures.
"""
from __future__ import annotations

import hashlib
import html
import io
import json
import os
import posixpath
import re
import zipfile

from backend.services import presenter_view as pv

#: The kit sub-folder that holds it (kits.js hides it from the file list).
FOLDER_PREFIX = "interactive script"
#: The largest zip read. Bobcat's is 7.6 MB, its 24 clips included.
MAX_BYTES = 100 * 1024 * 1024
#: The largest page and the largest picture taken out of it.
MAX_HTML = 5 * 1024 * 1024
MAX_IMAGE = 15 * 1024 * 1024
_IMAGE_TYPES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
                "gif": "image/gif", "webp": "image/webp", "bmp": "image/bmp"}
#: Bumped when the page drawn here changes, so cached pages are redrawn.
_VERSION = "html-1"
_DATA = re.compile(r'<script\b[^>]*\bid\s*=\s*["\']data["\'][^>]*>(.*?)</script\s*>',
                   re.S | re.I)
#: Inline tags the narration may carry.
_INLINE = frozenset({"em", "strong", "b", "i", "u", "br", "sub", "sup"})


class NotATalkTrack(ValueError):
    """The zip holds no page this module can read."""


def is_package(resource) -> bool:
    """A zip in the kit's interactive-script folder."""
    if (getattr(resource, "extension", None) or "").lower() != "zip":
        return False
    top = (getattr(resource, "subfolder", None) or "").split("/")[0].strip().lower()
    return top.startswith(FOLDER_PREFIX)


def package(resources):
    """The kit's interactive-script zip, or None."""
    return next((r for r in resources if getattr(r, "item_id", None) and is_package(r)), None)


def cache_key(asset_id: str, resource, clips: dict) -> str:
    """The zip's version and the kit's clips: a clip added later redraws it."""
    raw = "|".join([_VERSION, pv.cache_key(asset_id, resource)]
                   + sorted(f"{p}={r.item_id}" for p, r in clips.items()))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


# ─────────────────────────────────────────────────────────── reading the zip

class _Zip:
    """The zip, the page found in it and the folder that page sits in."""

    def __init__(self, data: bytes):
        try:
            self.z = zipfile.ZipFile(io.BytesIO(data))
        except (zipfile.BadZipFile, ValueError) as exc:
            raise NotATalkTrack("not a zip") from exc
        self.names = {i.filename: i for i in self.z.infolist() if not i.is_dir()}
        self.lower = {n.lower(): n for n in self.names}
        self.name, self.page, self.data, self.base = self._find()

    def _find(self):
        pages = sorted((n for n in self.names
                        if n.lower().endswith((".html", ".htm")) and "__macosx/" not in n.lower()),
                       key=lambda n: (n.count("/"), n.lower()))
        for name in pages:
            if self.names[name].file_size > MAX_HTML:
                continue
            text = self.z.read(name).decode("utf-8", errors="replace")
            m = _DATA.search(text)
            if not m:
                continue
            try:
                data = json.loads(m.group(1))
            except ValueError:
                continue
            if _readable(data):
                return name, text, data, posixpath.dirname(name)
        raise NotATalkTrack("no talk track in the zip")

    def image(self, src: str) -> tuple[str, bytes] | None:
        """A picture the page names, relative to the page; None when the zip
        has no such picture or it is not one."""
        src = (src or "").strip()
        if not src or re.match(r"^[a-z][a-z0-9+.-]*:", src, re.I) or src.startswith("/"):
            return None
        path = posixpath.normpath(posixpath.join(self.base, src))
        if path.startswith(".."):
            return None
        name = self.lower.get(path.lower())
        kind = _IMAGE_TYPES.get(path.rsplit(".", 1)[-1].lower())
        if name is None or kind is None or self.names[name].file_size > MAX_IMAGE:
            return None
        return kind, self.z.read(name)


def _readable(data) -> bool:
    return (isinstance(data, dict) and isinstance(data.get("sections"), list)
            and bool(data["sections"])
            and all(isinstance(s, dict) and isinstance(s.get("tiles"), list)
                    for s in data["sections"]))


# ─────────────────────────────────────────────────────────── drawing

def _e(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _secs(value) -> int:
    try:
        return max(0, int(round(float(value))))
    except (TypeError, ValueError):
        return 0


def _fmt(value) -> str:
    s = _secs(value)
    return f"{s // 60}:{s % 60:02d}"


def _inline(text) -> str:
    """Narration: its text escaped, its stage directions kept."""
    cleaner = pv._Cleaner(lambda href: None, lambda src: None, keep=_INLINE)
    cleaner.feed(str(text or ""))
    cleaner.close()
    return cleaner.result()


def _list(value) -> list:
    return value if isinstance(value, list) else []


def _intro(page_text: str, *, asset_id: str, image_url) -> str:
    """The page's own heading and introduction, up to where the generator's
    sections start, through the same cleaner as a Word script."""
    body = page_text
    head = re.search(r"</head\s*>", body, re.I)
    if head:
        body = body[head.end():]
    cut = re.search(r"<main\b|<div[^>]*\bid\s*=\s*[\"']sections[\"']", body, re.I)
    if cut:
        body = body[:cut.start()]
    out, _ = pv.clean(body, asset_id=asset_id, base_folder="", clips={}, image_url=image_url)
    return re.sub(r">\s+<", "><", out).strip()


class _Drawer:
    def __init__(self, asset_id: str, clips: dict, picture):
        self.asset_id = asset_id
        self.picture = picture                       # zip path -> image URL or None
        self.by_path = clips
        self.by_name = {}
        for path, r in clips.items():
            self.by_name.setdefault(posixpath.basename(path), r)
        self.links = 0
        self.played: set[str] = set()
        self.missing: list[str] = []

    def clip_file(self, cl: dict):
        name = f"{cl.get('file')}.mp4"
        want = f"clips/{name}"
        r = self.by_path.get(want.lower()) or self.by_name.get(name.lower())
        if r is None and want not in self.missing:
            self.missing.append(want)
        return r

    def figure(self, src: str, note, cls: str = "tt-figure") -> str:
        url = self.picture(src)
        if not url:
            return ""
        cap = f"<figcaption>{_e(note)}</figcaption>" if note else ""
        return f'<figure class="{cls}"><img src="{_e(url)}" alt="" loading="lazy">{cap}</figure>'

    def clip(self, cl: dict) -> str:
        if not isinstance(cl, dict) or not cl.get("file"):
            return ""
        r = self.clip_file(cl)
        poster = self.picture(cl.get("poster") or f"posters/{cl['file']}.jpg")
        img = f'<img src="{_e(poster)}" alt="" loading="lazy">' if poster else ""
        cap = (f'<span class="tt-shot__cap"><span class="tt-shot__path">{_e(cl.get("path") or cl["file"])}</span>'
               f'<span class="tt-shot__dur">{_fmt(cl.get("secs"))}</span>'
               + (f'<span class="tt-shot__note">{_e(cl.get("note"))}</span>' if cl.get("note") else "")
               + "</span>")
        if r is None:
            return (f'<div class="tt-shot tt-shot--missing" title="This clip is not in the kit">'
                    f'<span class="tt-shot__pic">{img}</span>{cap}</div>')
        self.links += 1
        self.played.add(r.item_id)
        return (f'<a class="tt-clip tt-shot" href="#/asset/{_e(self.asset_id)}/file/{_e(r.item_id)}"'
                f' data-clip="{_e(r.item_id)}" data-name="{_e(r.name)}">'
                f'<span class="tt-shot__pic">{img}<span class="tt-shot__play" aria-hidden="true">'
                f'&#9654;</span></span>{cap}</a>')

    def tile(self, t: dict) -> str:
        clips = [c for c in _list(t.get("clips")) if isinstance(c, dict)]
        kind = ("Still" if _secs(clips[0].get("secs")) <= 2 else "Video") if clips else "Spoken"
        head = (f'<div class="tt-card__head"><span class="tt-ref">{_e(t.get("ref"))}</span>'
                f'<span class="tt-card__title">{_e(t.get("t"))}</span>'
                f'<span class="tt-kind">{kind}</span>'
                + (f'<span class="tt-persona">{_e(t.get("persona"))}</span>' if t.get("persona") else "")
                + f'<span class="tt-dur">{_fmt(t.get("dur"))}</span></div>')
        say = ""
        if t.get("move"):
            say += ('<div class="tt-move"><div class="tt-label">As you move \u2014 say this while '
                    f'you click</div><p>{_inline(t["move"])}</p></div>')
        prompt = t.get("prompt")
        if isinstance(prompt, dict) and prompt.get("q"):
            say += (f'<div class="tt-prompt"><div class="tt-label">{_e(prompt.get("l"))}</div>'
                    f'<q>{_e(prompt["q"])}</q></div>')
        say += "".join(f"<p>{_inline(p)}</p>" for p in _list(t.get("say")))
        shots = "".join(self.figure(f"screens/{s.get('file')}", s.get("note"))
                        for s in _list(t.get("screens")) if isinstance(s, dict) and s.get("file"))
        shots += "".join(self.clip(c) for c in clips)
        visuals = ""
        if shots:
            label = "The tile you tap" if clips else "On screen"
            visuals = f'<div class="tt-visuals"><div class="tt-label">{label}</div>{shots}'
            if clips:
                footage = sum(_secs(c.get("secs")) for c in clips)
                visuals += (f'<div class="tt-cliptotal"><b>{_fmt(footage)}</b> of footage in a '
                            f'<b>{_fmt(t.get("dur"))}</b> tile \u2014 it stays open while you talk.</div>')
            visuals += "</div>"
        products = [p for p in _list(t.get("products")) if isinstance(p, dict) and p.get("n")]
        prods = ""
        if products:
            prods = ('<div class="tt-products"><span class="tt-label">In this tile</span>'
                     + "".join(f'<span class="tt-prod{" tt-prod--ext" if p.get("ext") else ""}">'
                               f'{_e(p["n"])}</span>' for p in products) + "</div>")
        edge = " tt-card--edge" if t.get("edge") else ""
        return (f'<article class="tt-card{edge}">{head}<div class="tt-card__cols">'
                f'<div class="tt-say">{say}</div>{visuals}</div>{prods}</article>')

    def section(self, i: int, s: dict) -> str:
        tiles = [t for t in s["tiles"] if isinstance(t, dict)]
        footage = sum(_secs(c.get("secs")) for t in tiles for c in _list(t.get("clips"))
                      if isinstance(c, dict))
        meta = f"{len(tiles)} tile{'' if len(tiles) == 1 else 's'} \u00b7 {_fmt(s.get('dur'))}"
        if footage:
            meta += f" \u00b7 {_fmt(footage)} footage"
        out = (f'<section class="tt-sec" id="tt-s{i}"><div class="tt-sec__head">'
               f'<span class="tt-sn">{_e(s.get("n"))}</span><h2>{_e(s.get("title"))}</h2>'
               f'<span class="tt-meta">{meta}</span></div>')
        if s.get("nav"):
            out += f'<p class="tt-nav">{_e(s["nav"])}</p>'
        screen = s.get("screen")
        if isinstance(screen, dict) and screen.get("file"):
            out += self.figure(f"screens/{screen['file']}", screen.get("note"))
        return out + "".join(self.tile(t) for t in tiles) + "</section>"


def draw(data: dict, page_text: str, *, asset_id: str, clips: dict, picture) -> tuple[str, dict]:
    """(the page, facts) from the generator's data. `picture` turns a path
    inside the zip into an image URL, or None."""
    d = _Drawer(asset_id, clips, picture)
    sections = [s for s in data["sections"] if isinstance(s, dict)]
    tiles = sum(len(s["tiles"]) for s in sections)
    intro = _intro(page_text, asset_id=asset_id, image_url=picture)
    chips = [("Sections", len(sections)), ("Tiles", tiles)]
    if data.get("clipSecs"):
        chips.append(("Footage", _fmt(data["clipSecs"])))
    if isinstance(data.get("words"), int):
        chips.append(("Spoken words", f"{data['words']:,}"))
    if data.get("total"):
        chips.append(("Written for", _fmt(data["total"])))
    budget = ('<div class="tt-budget">' + "".join(
        f'<span class="tt-chip">{_e(k)} <b>{_e(v)}</b></span>' for k, v in chips) + "</div>")
    toc = ('<nav class="tt-toc" aria-label="Sections">' + "".join(
        f'<a class="tt-anchor" data-to="tt-s{i}" role="link" tabindex="0">'
        f'<span class="tt-sn">{_e(s.get("n"))}</span>{_e(s.get("title"))}</a>'
        for i, s in enumerate(sections)) + "</nav>")
    body = "".join(d.section(i, s) for i, s in enumerate(sections))
    page = (f'<div class="tt-xdp">{toc}<header class="tt-intro">{intro}{budget}</header>'
            f"{body}</div>")
    return page, {"clip_links": d.links, "clips": len(d.played), "missing": d.missing,
                  "tiles": tiles, "sections": len(sections)}


# ─────────────────────────────────────────────────────────── build + cache

def build(mirror_dir: str, key: str, data: bytes, *, asset_id: str, item_id: str,
          clips: dict) -> dict:
    """Read, draw and cache one interactive script; the cached page.
    NotATalkTrack when the zip holds none (the caller falls back to Word)."""
    z = _Zip(data)
    images: list[tuple[str, bytes]] = []
    seen: dict[str, str | None] = {}
    prefix = f"/api/assets/{asset_id}/presenter/{item_id}/img/"

    def picture(src: str):
        if src in seen:
            return seen[src]
        found = z.image(src)
        url = None
        if found is not None:
            images.append(found)
            url = prefix + str(len(images) - 1)
        seen[src] = url
        return url

    page_html, facts = draw(z.data, z.page, asset_id=asset_id, clips=clips, picture=picture)
    folder = pv._folder(mirror_dir, key)
    os.makedirs(folder, exist_ok=True)
    for n, (_, blob) in enumerate(images):
        pv._write(os.path.join(folder, f"img-{n}"), blob)
    page = {"html": page_html, "images": [kind for kind, _ in images], "source": "html",
            "page": posixpath.basename(z.name), **facts}
    pv._write(os.path.join(folder, "page.json"), json.dumps(page).encode("utf-8"))
    return page


def mark_unreadable(mirror_dir: str, key: str) -> dict:
    """Remember that this version of the zip holds no talk track, so the
    view falls back to Word without downloading it again."""
    folder = pv._folder(mirror_dir, key)
    os.makedirs(folder, exist_ok=True)
    page = {"unreadable": True}
    pv._write(os.path.join(folder, "page.json"), json.dumps(page).encode("utf-8"))
    return page
