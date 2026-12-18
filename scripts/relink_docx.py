"""Point a talk track's links to its clips at the Hub (Enablement Kits, 2026-12-18).

An Enablement Kit's script (Bobcat XDP's Bobcat_IPL_Talk_Track.docx) links
each tile to its clip by a path next to the document -- "clips/Market_1.1.mp4".
Opened from SharePoint or the Hub, such a link goes nowhere. This rewrites
every such link to the Hub's link for that file in the kit:

    clips/Market_1.1.mp4
    -> https://tmh.ptcxc.com/#/asset/bobcat-xdp/file?path=clips/Market_1.1.mp4

which the Hub page resolves by the file's path in the kit
(static/js/hub/kits.js fileByPath) and opens in its preview, after sign-in
if need be. The link's text, the document's look and every other part of
the file are left as they were: only the hyperlink targets in word/_rels/
change. Web links (http, https, mailto) are not touched.

Run it before the kit is uploaded, with the id the kit's folder name gives
(the Hub's slug of it: "Bobcat XDP" -> bobcat-xdp), and check the id once
the kit is in the Hub. Nothing here reaches the network.

    python scripts/relink_docx.py Bobcat_IPL_Talk_Track.docx out.docx \\
        --kit-id bobcat-xdp --files clips.zip --dry-run

`--files`: the kit's files, a folder or a zip, to check that every link has
its file (a zip's paths are taken from its "clips/..." entries; __MACOSX is
ignored). Without it nothing is checked.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import zipfile
from urllib.parse import quote, unquote

DEFAULT_BASE = "https://tmh.ptcxc.com"
_REL = re.compile(r"<Relationship\b[^>]*/>")
_ATTR = re.compile(r'(\w+)="([^"]*)"')
_WEB = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|#)", re.I)
HYPERLINK = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"


def hub_link(base: str, kit_id: str, path: str) -> str:
    return (base.rstrip("/") + "/#/asset/" + quote(kit_id, safe="")
            + "/file?path=" + quote(path, safe="/"))


def local_target(target: str) -> str | None:
    """The kit-relative path a link names, or None for a web link."""
    if not target or _WEB.match(target):
        return None
    path = unquote(target).replace("\\", "/")
    while path.startswith("./"):
        path = path[2:]
    return path or None


def _xml_attr(value: str) -> str:
    return value.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")


def _unxml(value: str) -> str:
    return value.replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


def rewrite_rels(xml: str, base: str, kit_id: str) -> tuple[str, list[tuple[str, str]]]:
    """(the relationships file with local hyperlinks rewritten, [(old, new)])."""
    changes: list[tuple[str, str]] = []

    def one(m: re.Match) -> str:
        tag = m.group(0)
        attrs = dict(_ATTR.findall(tag))
        if attrs.get("Type") != HYPERLINK:
            return tag
        old = _unxml(attrs.get("Target", ""))
        path = local_target(old)
        if path is None:
            return tag
        new = hub_link(base, kit_id, path)
        changes.append((old, new))
        tag = tag.replace(f'Target="{attrs["Target"]}"', f'Target="{_xml_attr(new)}"', 1)
        if "TargetMode=" not in tag:
            tag = tag.replace("/>", ' TargetMode="External"/>', 1)
        return tag

    return _REL.sub(one, xml), changes


def known_files(where: str) -> set[str]:
    """Kit-relative paths of the files at `where`, a folder or a zip."""
    if zipfile.is_zipfile(where):
        with zipfile.ZipFile(where) as z:
            return {n for n in z.namelist()
                    if not n.endswith("/") and not n.startswith("__MACOSX/")}
    out = set()
    for root, _dirs, files in os.walk(where):
        for name in files:
            out.add(os.path.relpath(os.path.join(root, name), where).replace(os.sep, "/"))
    return out


def relink(src: str, dst: str | None, kit_id: str, base: str = DEFAULT_BASE,
           files: set[str] | None = None) -> list[tuple[str, str]]:
    """Rewrite `src` into `dst` (None: only report). Returns every change, in
    document order; raises ValueError naming any link without its file."""
    changes: list[tuple[str, str]] = []
    rewritten: dict[str, bytes] = {}
    with zipfile.ZipFile(src) as z:
        for info in z.infolist():
            if info.filename.startswith("word/_rels/") and info.filename.endswith(".rels"):
                xml = z.read(info).decode("utf-8")
                new_xml, found = rewrite_rels(xml, base, kit_id)
                if found:
                    rewritten[info.filename] = new_xml.encode("utf-8")
                    changes += found
        if files is not None:
            lower = {f.lower() for f in files}
            missing = sorted({local_target(old) for old, _ in changes
                              if local_target(old).lower() not in lower})
            if missing:
                raise ValueError("No file for these links: " + ", ".join(missing))
        if dst is not None:
            with zipfile.ZipFile(dst, "w") as out:
                for info in z.infolist():
                    out.writestr(info, rewritten.get(info.filename) or z.read(info))
    return changes


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("src", help="the .docx to read")
    p.add_argument("dst", nargs="?", help="the .docx to write (not with --dry-run)")
    p.add_argument("--kit-id", required=True, help="the kit's id in the Hub, e.g. bobcat-xdp")
    p.add_argument("--base", default=DEFAULT_BASE, help=f"the Hub's address (default {DEFAULT_BASE})")
    p.add_argument("--files", help="the kit's files, a folder or a zip, to check every link has one")
    p.add_argument("--dry-run", action="store_true", help="list the changes, write nothing")
    args = p.parse_args(argv)
    if not args.dry_run and not args.dst:
        p.error("give the .docx to write, or --dry-run")
    if args.dst and os.path.abspath(args.dst) == os.path.abspath(args.src):
        p.error("write to a new file; the original is kept")
    files = known_files(args.files) if args.files else None
    try:
        changes = relink(args.src, None if args.dry_run else args.dst, args.kit_id,
                         args.base, files)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    for old, new in dict.fromkeys(changes):
        print(f"{old}  ->  {new}")
    print(f"{len(changes)} links ({len(set(o for o, _ in changes))} files)"
          + (", nothing written (dry run)" if args.dry_run else f", written to {args.dst}"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
