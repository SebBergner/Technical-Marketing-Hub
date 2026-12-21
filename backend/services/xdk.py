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
  still see kits, marked as a preview.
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


def may_see(can_internal: bool, can_admin: bool, switched_on: bool) -> bool:
    """Whether kits exist for a person: PTC Only access, and either the
    switch is on or they administer the Hub (who see them as a preview)."""
    return bool(can_internal and (switched_on or can_admin))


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
    kits = {r["id"] for r in rows if r.get("type") == KIT_TYPE}
    for_demo: dict[str, list[str]] = {}
    for kit_id in sorted(kits):
        for demo_id in (state.get(kit_id) or {}).get("for_demos") or []:
            if demo_id not in kits:
                for_demo.setdefault(demo_id, []).append(kit_id)
    out = []
    for r in rows:
        if r.get("type") == KIT_TYPE:
            own = state.get(r["id"]) or {}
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
