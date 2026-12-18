"""Coverage: what the Hub holds per capability area and per release
(Elio, 2026-12-11; built 2026-12-14, Creo first).

Elio's question for Brian Thompson (GM of Creo): for each Creo extension or
capability, what has been released -- videos, Live Demo Kits, Video Demo
Kits --, how old it is, and which Creo release it shows. The Hub's own
Dashboard gets a Coverage tab for it; the 2026-12-11 deck (docs, untracked)
was the one-off version of the same counts.

Everything that is a judgement lives in settings, not in code, so Elio's
answers change a file, not the program (Liwei, 2026-12-14: "按你觉得最优的
方式开始推进，确保之后可以返回来进行修改"). `DEFAULTS` is the first draft;
`owned/coverage_settings.json` replaces any of its keys per product.

What a demo is credited with, and on what evidence (`row`):

* **Which demos.** The product's videos, LDKs and VDKs as the Hub lists
  them, less those whose only Creo-umbrella products are
  `excluded_products` (Creo Illustrate, Creo View, Creo Elements/Direct:
  Elio, 2026-12-14, the CAD segment is Creo and Mathcad).
* **Release.** Set on the Hub by a reviewer > not on Creo's release train
  (Mathcad keeps its own versions: "n/a") >
  the folder's Product Version column > a version named in the title > the
  release current on its date. A date within `launch_window_days` before a
  launch counts for the coming release (teasers and launch videos; Elio's
  rule), and any date that close to a launch is low confidence.
* **Capability areas.** Set on the Hub by a reviewer > the demo's products
  (Creo Simulation Live -> Simulation) > an AI suggestion imported from
  `owned/coverage_suggestions.json` > words in the title. A demo may sit in
  more than one area. Only a reviewer's choice counts as reviewed.
* **Freshness.** A video by its age (publish date). A kit by how many
  releases it is behind the current one: a kit's date is its files' last
  edit, not when it was made (32 LDKs and 17 VDKs "date" from 2019-11). A
  demo confirmed Still current is Fresh while that lasts.

The Hub's values are kept here, in `owned/coverage_tags.json`, not written
to SharePoint: 188 of the 507 Creo demos are Consensus videos, which the
Hub never writes to, and a capability area is the Hub's own grouping.
Keyed like consensus_overrides: a Consensus demo by its uuid (its Hub id is
made from its title), everything else by its Hub id (renames rewrite owned
files, json_repo.adopt_new_ids).

Refreshed once a month, not on every visit (Liwei, 2026-12-14): `tick`, from
the app's scheduler loop, takes a snapshot when the month has none, and a
reviewer may take one at once. Snapshots are kept in `owned/coverage/`, one
per day taken, so months can be compared and the quarterly deck can be made
from them.
"""
from __future__ import annotations

import copy
import logging
import os
import re
from datetime import date, datetime, timedelta, timezone

from backend.config import settings

log = logging.getLogger(__name__)

TAGS_FILE = "coverage_tags"
SUGGESTIONS_FILE = "coverage_suggestions"
SETTINGS_FILE = "coverage_settings"
SNAPSHOT_DIR = "coverage"

NOT_VERSIONED = "n/a"
TYPE_LABEL = {"video": "Video", "ldk": "Live Demo Kit", "vdk": "Video Demo Kit"}
KIT_TYPES = ("ldk", "vdk")

# ─────────────────────────────────────────────────────────────── settings
#: Creo, as of 2026-12-14. Liwei asked PTC Copilot (internal sources) the
#: questions Elio had not answered yet and took its answers as the standard:
#: launch dates from PTC's announcements and the Creo 2027 launch gate; the
#: capability areas from "Creo Design Packages and Solution Capabilities"
#: (Aug 2026) and the MCAD rows of "New Product Management Who To Call"
#: (2026-11-20), which also name each area's product manager (`owner`); kits
#: go Stale once their release is past standard support (4 years from FCS,
#: Creo 8 on: "Release nomenclature policy - cross-segment"). Video
#: thresholds are Elio's prototype's: no PTC rule was found. Every key may be
#: replaced in coverage_settings.json.
_ANNOUNCED = ("PTC launch announcement (via PTC Copilot, 2026-12-14); FCS date in the "
              "Product Release Calendar (CS358303) not checked.")

DEFAULTS: dict[str, dict] = {
    "Creo": {
        "product": "Creo",
        "types": ["video", "ldk", "vdk"],
        "releases": [
            {"name": "Creo 4.0", "ga": "2016-11-15", "source": _ANNOUNCED},
            {"name": "Creo 5.0", "ga": "2018-03-19", "source": _ANNOUNCED},
            {"name": "Creo 6.0", "ga": "2019-03-19", "source": _ANNOUNCED},
            {"name": "Creo 7.0", "ga": "2020-04-14", "source": _ANNOUNCED},
            {"name": "Creo 8.0", "ga": "2021-04-28", "source": _ANNOUNCED},
            {"name": "Creo 9.0", "ga": "2022-05-04", "source": _ANNOUNCED},
            {"name": "Creo 10.0", "ga": "2023-05-16", "source": _ANNOUNCED},
            {"name": "Creo 11.0", "ga": "2024-05-08", "source": _ANNOUNCED},
            {"name": "Creo 12.0", "ga": "2025-06-04", "source": _ANNOUNCED},
            # The first on-premises Creo 13 build is 13.4.0.0 (Creo 13.4 NPI).
            {"name": "Creo 13.0", "ga": "2026-06-10", "source": _ANNOUNCED},
            # Named by year from here on; it follows Creo 13.4 (Creo 2027 NPI).
            {"name": "Creo 2027", "ga": "2026-11-04",
             "source": "Planned GA of 2027.2.0.0 in 'Launch Gate 1 - Creo 2027.2.0.0 Product "
                       "Release Intent' (the CSM NPI says 2026-11-05; marketing launch at PTC "
                       "NEXT 2026-12-01). Via PTC Copilot, 2026-12-14."},
        ],
        "earlier": "Creo 3.0 or earlier",
        #: Products with versions of their own: a demo showing only these is
        #: not on Creo's release train. Matched as name prefixes.
        "own_versions": ["Mathcad", "Creo Illustrate", "Creo View", "Creo Elements/Direct"],
        #: Left out of the count altogether: a demo showing only these is not
        #: counted (one that also shows Creo is). Elio, 2026-12-14: "For the
        #: CAD segment it should only be Creo, Creo Parametric and Mathcad".
        #: Matched as name prefixes.
        "excluded_products": ["Creo Illustrate", "Creo View", "Creo Elements/Direct"],
        "launch_window_days": 45,
        "freshness": {"video_fresh_days": 365, "video_aging_days": 730,
                      "kit_fresh_behind": 1, "kit_aging_behind": 4},
        "areas": [
            {"name": "Product Launch",
             "owner": "",
             "definition": "Release-level content: what's new, launch teasers and release "
                            "overviews.",
             "products": [],
             "keywords": ["what's new", "whats new", "what is new", "launch",
                          "release highlights", "release overview", "new in creo"]},
            {"name": "Core Part Modeling",
             "owner": "Martin Neumueller; Darrsan Raveendran (sketcher, feature operations)",
             "definition": "Parametric part modelling: sketching, features, multibody, flexible"
                            " (direct) modelling, design reuse.",
             "products": ["Creo FMX", "Creo Elements/Pro", "Creo Performance Advisor"],
             "keywords": ["part modeling", "part modelling", "multibody", "multi-body",
                          "flexible modeling", "sketch", "sketcher", "family table",
                          "modelcheck"]},
            {"name": "Assembly Design & Mechanisms",
             "owner": "Arnaud Van de Veerdonk",
             "definition": "Assemblies, large assemblies, mechanisms and motion, fasteners and "
                            "frameworks (AAX, IFX, AFX, MDO).",
             "products": ["Creo AAX", "Creo IFX", "Creo AFX", "Creo MDO", "Creo Mechanism"],
             "keywords": ["assembly", "assemblies", "mechanism", "mechanisms", "kinematic",
                          "fastener", "fasteners", "framework"]},
            {"name": "Industrial Design & Surfacing",
             "owner": "Mark Fischer",
             "definition": "Industrial design, Style and Freestyle surfacing, ISDX, reverse "
                            "engineering, human factors.",
             "products": ["Creo ISDX", "Creo REX", "Creo Human Factors"],
             "keywords": ["surfacing", "freestyle", "isdx", "reverse engineering",
                          "industrial design", "subdivision", "human factors"]},
            {"name": "Sheet Metal & Weld Design",
             "owner": "Darrsan Raveendran (sheet metal); Irena Roggeveen (welding)",
             "definition": "Sheet metal parts and welded fabrications.",
             "products": [],
             "keywords": ["sheet metal", "sheetmetal", "weld", "welds", "welding"]},
            {"name": "Model-Based Definition & Tolerancing",
             "owner": "Michael Fridman",
             "definition": "MBD, GD&T Advisor, tolerance analysis and 2D documentation: the 3D "
                            "model as the source of manufacturing information.",
             "products": ["Creo EZ Tolerance", "Creo MBD", "Creo GD&T Advisor",
                          "Creo Tolerance Analysis"],
             "keywords": ["model-based definition", "model based definition", "mbd", "gd&t",
                          "tolerance", "tolerancing", "drawing", "drawings", "detailing"]},
            {"name": "Simulation & Analysis",
             "owner": "Todd Kraft",
             "definition": "Structural, thermal, flow, mold-flow and electrical analysis: Creo "
                            "Simulation Live, Creo Simulate, Creo Ansys Simulation, Flow "
                            "Analysis, Mold Analysis, Clearance and Creepage.",
             "products": ["Creo Simulation Live", "Creo Simulate", "Creo Ansys Simulation",
                          "Creo CFD", "Creo Flow Analysis", "Creo Mold Analysis",
                          "Creo Clearance and Creepage"],
             "keywords": ["simulation", "ansys", "cfd", "flow analysis", "structural analysis",
                          "thermal analysis", "fea", "mold analysis", "mold flow", "creepage",
                          "fatigue"]},
            {"name": "Generative Design & Optimization",
             "owner": "Todd Kraft",
             "definition": "Generative design and topology optimisation (GDX, GTO).",
             "products": ["Creo Generative Design", "Creo Generative", "Creo GDX", "Creo GTO"],
             "keywords": ["generative", "topology optimization", "topology optimisation"]},
            {"name": "Behavioral Modeling & Design Exploration",
             "owner": "Todd Kraft (BMX); Arnaud Van de Veerdonk (DEX, Options Modeler)",
             "definition": "Goal-driven design studies and optimisation (BMX), design "
                            "exploration (DEX), Options Modeler.",
             "products": ["Creo BMX", "Creo Behavioral Modeling", "Creo DEX",
                          "Creo Options Modeler"],
             "keywords": ["behavioral modeling", "behavioural modelling", "bmx",
                          "design exploration", "design study", "design studies",
                          "options modeler"]},
            {"name": "Additive Manufacturing",
             "owner": "Jose Coronado",
             "definition": "Designing for and preparing 3D printing, lattices included (AMX).",
             "products": ["Creo AMX", "Creo Additive Manufacturing"],
             "keywords": ["additive", "3d print", "3d printing", "lattice"]},
            {"name": "Subtractive Manufacturing & NC",
             "owner": "Jose Coronado",
             "definition": "Machining and NC programming: milling, turning, high-speed and "
                            "production machining, NC sheet metal.",
             "products": ["Creo Advanced Manufacturing", "Creo Automated Manufacturing",
                          "Creo NC"],
             "keywords": ["machining", "cnc", "toolpath", "nc programming", "milling", "turning",
                          "automated manufacturing", "advanced manufacturing"]},
            {"name": "Mold, Tooling & Die Design",
             "owner": "Jose Coronado",
             "definition": "Mold, die and tooling design (TDO, EMX, PDX).",
             "products": ["Creo MMX", "Creo EMX", "Creo PDX", "Creo Tool Design"],
             "keywords": ["mold design", "mould", "moldbase", "tooling", "die design",
                          "progressive die", "casting"]},
            {"name": "Composite Design & Manufacturing",
             "owner": "",
             "definition": "Composite parts: plies, laminates and their manufacture (CDM, CDMA).",
             "products": ["Creo Composite Design & Manufacturing", "Creo CDM"],
             "keywords": ["composite", "composites", "ply", "plies", "laminate"]},
            {"name": "Routed Systems & Electrical Design",
             "owner": "Alex Yaroshenko",
             "definition": "Piping, cabling, harnesses, schematics and ECAD-MCAD collaboration "
                            "(PCX, HMX, Creo Schematics).",
             "products": ["Creo Piping and Cabling", "Creo Piping and Cableing", "Creo PCX",
                          "Creo HMX", "Creo Schematics", "Creo ECAD"],
             "keywords": ["piping", "cabling", "harness", "routed systems", "schematic",
                          "schematics", "wiring", "ecad", "electrical"]},
            {"name": "Multi-CAD Collaboration & Data Exchange",
             "owner": "Jon Fobert",
             "definition": "Other CAD formats and neutral data: Unite, collaboration "
                            "extensions, data exchange, legacy data migration.",
             "products": ["Creo Unite", "Creo Collaboration"],
             "keywords": ["multi-cad", "multicad", "unite technology", "creo unite",
                          "collaboration extension", "data exchange", "interoperability",
                          "legacy data", "solidworks", "catia", "inventor"]},
            {"name": "Visualization & Design Communication",
             "owner": "Irena Roggeveen (rendering); Jon Fobert (AR Design Share, 3D PDF)",
             "definition": "Rendering, augmented reality and sharing designs: Render Studio, AR"
                            " Design Share, 3D PDF.",
             "products": ["Creo Render Studio", "Creo AR Design Share", "Creo 3D PDF"],
             "keywords": ["render", "rendering", "render studio", "augmented reality",
                          "ar design share", "3d pdf", "keyshot", "visualization",
                          "visualisation"]},
            {"name": "Connected Product Design",
             "owner": "Arnaud Van de Veerdonk",
             "definition": "Designing with real-world data from connected products: Creo "
                            "Product Insight with ThingWorx.",
             "products": ["Creo Product Insight"],
             "keywords": ["product insight", "iot", "sensor", "sensors", "thingworx",
                          "digital twin"]},
            {"name": "AI-Assisted Design",
             "owner": "Alex Yaroshenko",
             "definition": "AI in Creo: Creo AI Assist, Advise and Automate.",
             "products": ["Creo AI"],
             "keywords": ["creo ai", "ai assist", "ai advice", "ai advise", "ai automate",
                          "artificial intelligence", "machine learning"]},
            {"name": "Creo+ Cloud",
             "owner": "Mark Fischer (Creo+); Nihal Velpanur (real-time collaboration, licensing)",
             "definition": "Creo+ (SaaS): cloud licensing, real-time collaboration, Control "
                            "Center.",
             "products": ["Creo+"],
             "keywords": ["creo+", "creo plus", "real-time collaboration", "control center"]},
            {"name": "Windchill Integration",
             "owner": "Jack Egan",
             "definition": "Creo with Windchill: data management, change and release.",
             "products": ["Windchill", "Windchill PDMLink", "Windchill Foundation & PDM"],
             "keywords": ["windchill", "pdm"]},
            {"name": "Engineering Calculations (Mathcad)",
             "owner": "Andrew McGough",
             "definition": "Mathcad and Mathcad Prime (own releases), and Mathcad in Creo "
                            "through Engineering Notebook.",
             "products": ["Mathcad", "Mathcad Prime"],
             "keywords": ["mathcad", "engineering notebook"]},
        ],
    },
}

PRODUCTS = tuple(DEFAULTS)


class CoverageError(ValueError):
    """A request this module refuses; says why."""


def _owned(name: str, data_dir: str | None = None) -> str:
    return os.path.join(data_dir or settings.data_dir, "owned", name)


def _read(path: str, default):
    from backend.repositories.json_repo import _read as read
    return read(path, default)


def _write(path: str, payload) -> None:
    from backend.repositories.json_repo import _atomic_write
    os.makedirs(os.path.dirname(path), exist_ok=True)
    _atomic_write(path, payload)


def _now() -> str:
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")


def _product(product: str) -> str:
    for p in PRODUCTS:
        if p.lower() == (product or "").strip().lower():
            return p
    raise CoverageError(f"No coverage for {product!r}; there is for {', '.join(PRODUCTS)}.")


def config(product: str = "Creo", data_dir: str | None = None) -> dict:
    """The product's settings: DEFAULTS with coverage_settings.json's keys
    laid over them, whole keys at a time."""
    product = _product(product)
    cfg = copy.deepcopy(DEFAULTS[product])
    saved = (_read(_owned(SETTINGS_FILE + ".json", data_dir), {}) or {}).get(product) or {}
    for key, value in saved.items():
        if key in cfg and key != "product":
            cfg[key] = value
    cfg["customised"] = sorted(k for k in saved if k in cfg and k != "product")
    return cfg


def save_config(product: str, values: dict, actor: str, data_dir: str | None = None) -> dict:
    """Replace some of a product's settings. `values` holds whole keys of
    DEFAULTS; a key set to null goes back to the default."""
    product = _product(product)
    unknown = sorted(set(values) - set(DEFAULTS[product]) - {"product"})
    if unknown:
        raise CoverageError("Unknown settings: " + ", ".join(unknown))
    path = _owned(SETTINGS_FILE + ".json", data_dir)
    store = _read(path, {}) or {}
    mine = dict(store.get(product) or {})
    for key, value in values.items():
        if key == "product":
            continue
        if value is None:
            mine.pop(key, None)
        else:
            mine[key] = value
    trial = copy.deepcopy(DEFAULTS[product])
    trial.update(mine)
    _check(trial)
    store[product] = mine
    store.setdefault("_changed", {})[product] = {"by": actor, "at": _now()}
    _write(path, store)
    return config(product, data_dir)


def _check(cfg: dict) -> None:
    """Refuse settings the counting cannot use."""
    names = [r.get("name") for r in cfg["releases"]]
    if not all(isinstance(n, str) and n.strip() for n in names) or len(set(names)) != len(names):
        raise CoverageError("Every release needs a name of its own.")
    dated = [r for r in cfg["releases"] if r.get("ga")]
    try:
        days = [date.fromisoformat(r["ga"]) for r in dated]
    except (TypeError, ValueError):
        raise CoverageError("A release date must read YYYY-MM-DD.") from None
    if days != sorted(days):
        raise CoverageError("Releases must be in the order they launched.")
    areas = [a.get("name") for a in cfg["areas"]]
    if not all(isinstance(n, str) and n.strip() for n in areas) or len(set(areas)) != len(areas):
        raise CoverageError("Every capability area needs a name of its own.")
    for key in ("own_versions", "excluded_products"):
        if not isinstance(cfg.get(key), list) or not all(isinstance(p, str) for p in cfg[key]):
            raise CoverageError(f"{key} must be a list of product names.")
    for key in ("video_fresh_days", "video_aging_days", "kit_fresh_behind", "kit_aging_behind"):
        if not isinstance(cfg["freshness"].get(key), int):
            raise CoverageError(f"freshness.{key} must be a whole number.")


# ─────────────────────────────────────────────────────────────── releases
def _number(name: str) -> str | None:
    """The number a release is known by: "Creo 11.0" -> "11", "Creo 2027" -> "2027"."""
    m = re.search(r"(20\d\d|\d{1,2})(?:\.\d+)*\s*$", name or "")
    return m.group(1) if m else None


def _known(cfg: dict) -> dict[str, str]:
    known = {}
    first = _number(cfg["releases"][0]["name"]) if cfg["releases"] else None
    if first and first.isdigit() and len(first) <= 2:
        for n in range(1, int(first)):
            known[str(n)] = cfg["earlier"]
    for r in cfg["releases"]:
        number = _number(r["name"])
        if number:
            known[number] = r["name"]
    return known


def version_release(text, cfg: dict) -> str | None:
    """A Product Version as SharePoint holds it -- "7.0", "Creo 8.0",
    "6.0.1.0", "10.0.0.1-001", "2027" -- as a release; None for "NA" or a
    number the calendar does not know. Two versions ("Creo 7.0 & Creo 5.0"):
    the first."""
    m = re.search(r"(?<!\d)(20\d\d|\d{1,2})(?:\.\d+)*", str(text or ""))
    return _known(cfg).get(m.group(1)) if m else None


def title_release(title: str, cfg: dict) -> str | None:
    """A version the title names: "Creo 13 Teaser", "What's New in Creo
    Parametric 11.0", "Creo 2027". Not "Mathcad Prime 10.0"."""
    m = re.search(r"\bCreo(?:\+|\s+[A-Za-z]+)?\s+(20\d\d|\d{1,2})(?:\.\d)?\b", title or "")
    return _known(cfg).get(m.group(1)) if m else None


def _calendar(cfg: dict) -> list[tuple[str, date]]:
    return [(r["name"], date.fromisoformat(r["ga"])) for r in cfg["releases"] if r.get("ga")]


def date_release(day: date | None, cfg: dict) -> tuple[str | None, str, str]:
    """(release, confidence, why) for a demo known only by its date."""
    if day is None:
        return None, "Low", "No date"
    calendar = _calendar(cfg)
    window = int(cfg.get("launch_window_days") or 0)
    current = None
    coming = None
    for name, launched in calendar:
        if launched <= day:
            current = (name, launched)
        elif coming is None:
            coming = (name, launched)
    if coming and window and (coming[1] - day).days <= window:
        return coming[0], "Low", (f"Published {(coming[1] - day).days} days before "
                                  f"{coming[0]} launched: likely launch content")
    if current is None:
        return (cfg["earlier"], "Low",
                f"Published before {calendar[0][0]}" if calendar else "No launch dates")
    since = (day - current[1]).days
    if window and since <= window:
        return current[0], "Low", (f"Published {since} days after {current[0]} launched: "
                                   "may still show the release before")
    return current[0], "Medium", "Current release on the publish date"


def versioned(products: list[str], cfg: dict) -> bool:
    """Whether a demo is on the product's release train: any of its
    products is the product's own and not one with versions of its own.
    A demo with no products at all counts as on it."""
    family = cfg["product"].lower()
    own = [p.lower() for p in cfg.get("own_versions") or []]
    mine = [p for p in (products or []) if p and p.lower().startswith(family)
            and not any(p.lower().startswith(o) for o in own)]
    others = [p for p in (products or []) if p and any(p.lower().startswith(o) for o in own)]
    return bool(mine) or not others


def release_of(asset, cfg: dict, tag: dict | None = None) -> dict:
    """{release, basis, confidence, why} -- see the module docstring."""
    tag = tag or {}
    if tag.get("release"):
        return {"release": tag["release"], "basis": "hub", "confidence": "High",
                "why": "Set on the Hub by " + (tag.get("by") or "a reviewer")}
    if not versioned(_get(asset, "products") or [], cfg):
        return {"release": NOT_VERSIONED, "basis": "own_versions", "confidence": "High",
                "why": "A product with releases of its own"}
    stated = version_release(_get(asset, "product_version"), cfg)
    if stated:
        return {"release": stated, "basis": "product_version", "confidence": "High",
                "why": f"Product Version: {_get(asset, 'product_version')}"}
    named = title_release(_get(asset, "title") or "", cfg)
    if named:
        return {"release": named, "basis": "title", "confidence": "High",
                "why": "Named in the title"}
    release, confidence, why = date_release(_as_date(_get(asset, "uploaded_at")), cfg)
    return {"release": release, "basis": "date" if release else "none",
            "confidence": confidence, "why": why}


# ────────────────────────────────────────────────────────── capability areas
def _phrase(word: str) -> re.Pattern:
    w = re.escape(word.lower())
    return re.compile(r"(?<![a-z0-9])" + w + r"(?![a-z0-9])")


def rule_areas(asset, cfg: dict) -> tuple[list[str], str, str]:
    """(areas, confidence, why) from the demo's products, else the words of
    its title. Products are the stronger evidence: someone chose them."""
    products = {p.lower() for p in (_get(asset, "products") or []) if p}
    by_product = [a["name"] for a in cfg["areas"]
                  if products & {p.lower() for p in a.get("products") or []}]
    if by_product:
        return by_product, "High", "From its products"
    title = (_get(asset, "title") or "").lower()
    by_word = [a["name"] for a in cfg["areas"]
               if any(_phrase(k).search(title) for k in a.get("keywords") or [])]
    if by_word:
        return by_word, "Medium", "From words in its title"
    return [], "", ""


def areas_of(asset, cfg: dict, tag: dict | None = None,
             suggestion: dict | None = None) -> dict:
    """{areas, basis, confidence, why, reviewed}."""
    tag = tag or {}
    if tag.get("areas") is not None:
        return {"areas": list(tag["areas"]), "basis": "hub", "confidence": "High",
                "why": "Set on the Hub by " + (tag.get("by") or "a reviewer"),
                "reviewed": True}
    found, confidence, why = rule_areas(asset, cfg)
    if found and confidence == "High":
        return {"areas": found, "basis": "products", "confidence": confidence, "why": why,
                "reviewed": False}
    names = {a["name"] for a in cfg["areas"]}
    if suggestion and [a for a in suggestion.get("areas") or [] if a in names]:
        return {"areas": [a for a in suggestion["areas"] if a in names], "basis": "ai",
                "confidence": suggestion.get("confidence") or "Medium",
                "why": suggestion.get("reason") or "Suggested by AI", "reviewed": False}
    if found:
        return {"areas": found, "basis": "title", "confidence": confidence, "why": why,
                "reviewed": False}
    return {"areas": [], "basis": "none", "confidence": "", "why": "Not tagged yet",
            "reviewed": False}


# ─────────────────────────────────────────────────────────────── freshness
def freshness(asset, release: str | None, cfg: dict, today: date) -> dict:
    """{status, why, age_days, behind}: Fresh, Aging, Stale or Not rated."""
    f = cfg["freshness"]
    published = _as_date(_get(asset, "uploaded_at"))
    age = (today - published).days if published else None
    until = _as_date(_get(asset, "still_current_until"))
    kind = _type(asset)
    behind = releases_behind(release, cfg, today)
    if until and until >= today:
        return {"status": "Fresh", "why": f"Confirmed Still current until {until.isoformat()}",
                "age_days": age, "behind": behind}
    if kind in KIT_TYPES:
        if behind is None:
            return {"status": "Not rated", "why": "A kit is rated by its release; it has none",
                    "age_days": age, "behind": None}
        status = ("Fresh" if behind <= f["kit_fresh_behind"] else
                  "Aging" if behind <= f["kit_aging_behind"] else "Stale")
        return {"status": status, "why": ("On the current release" if behind == 0 else
                                          f"{behind} release{'s' if behind != 1 else ''} behind"),
                "age_days": age, "behind": behind}
    if age is None:
        return {"status": "Not rated", "why": "No publish date", "age_days": None,
                "behind": behind}
    status = ("Fresh" if age <= f["video_fresh_days"] else
              "Aging" if age <= f["video_aging_days"] else "Stale")
    return {"status": status, "why": _age_words(age), "age_days": age, "behind": behind}


def releases_behind(release: str | None, cfg: dict, today: date) -> int | None:
    """How many releases behind the one current today; 0 for the current
    one and for a named release still to launch; None off the train."""
    if not release or release == NOT_VERSIONED:
        return None
    calendar = _calendar(cfg)
    launched = [name for name, ga in calendar if ga <= today]
    if not launched:
        return None
    names = [r["name"] for r in cfg["releases"]]
    if release == cfg["earlier"]:
        return len(launched)
    if release not in names:
        return None
    if release not in launched:
        return 0                       # announced, or named by year: not behind
    return len(launched) - 1 - launched.index(release)


def _age_words(days: int) -> str:
    if days < 60:
        return f"{days} days old"
    if days < 730:
        return f"{round(days / 30.44)} months old"
    return f"{days / 365.25:.1f} years old"


# ─────────────────────────────────────────────────────────────── one demo
def _get(asset, key):
    return asset.get(key) if isinstance(asset, dict) else getattr(asset, key, None)


def _type(asset) -> str:
    t = _get(asset, "type")
    return getattr(t, "value", t)


def _as_date(value) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def tag_key(asset) -> str:
    """Where a demo's Hub values are kept: a Consensus demo by its uuid,
    everything else by its id."""
    if _get(asset, "source") == "consensus" and _get(asset, "consensus_uuid"):
        return "consensus:" + _get(asset, "consensus_uuid")
    return _get(asset, "id")


def _where(asset) -> str:
    """Where a demo lives, as content_dashboard._where tells it (by source
    and id prefix), in the words the Coverage tab shows."""
    if _get(asset, "source") == "consensus":
        return "Consensus"
    asset_id = _get(asset, "id") or ""
    for prefix, label in (("page-", "Demo page only"), ("gxc-", "GXC Video"),
                          ("video-", "Demo Video")):
        if asset_id.startswith(prefix):
            return label
    return "Demo Catalog"


def row(asset, cfg: dict, today: date, tags: dict | None = None,
        suggestions: dict | None = None) -> dict:
    tag = (tags or {}).get(tag_key(asset)) or {}
    suggestion = (suggestions or {}).get(_get(asset, "id"))
    release = release_of(asset, cfg, tag)
    areas = areas_of(asset, cfg, tag, suggestion)
    fresh = freshness(asset, release["release"], cfg, today)
    published = _as_date(_get(asset, "uploaded_at"))
    until = _as_date(_get(asset, "still_current_until"))
    return {
        "id": _get(asset, "id"),
        "title": _get(asset, "title"),
        "type": _type(asset),
        "video_type": _get(asset, "content_depth"),
        "products": list(_get(asset, "products") or []),
        "segment": _get(asset, "segment"),
        "segments": list(_get(asset, "segments") or []),
        "library": _where(asset),
        "published": published.isoformat() if published else None,
        "date_stated": bool(_get(asset, "date_stated")),
        "product_version": _get(asset, "product_version"),
        "areas": areas["areas"],
        "areas_basis": areas["basis"],
        "areas_confidence": areas["confidence"],
        "areas_why": areas["why"],
        "reviewed": areas["reviewed"],
        "release": release["release"],
        "release_basis": release["basis"],
        "release_confidence": release["confidence"],
        "release_why": release["why"],
        "freshness": fresh["status"],
        "freshness_why": fresh["why"],
        "age_days": fresh["age_days"],
        "behind": fresh["behind"],
        "still_current_until": until.isoformat() if until else None,
        "customer_facing": bool(_get(asset, "customer_facing")),
        "gxc": bool(_get(asset, "gxc")),
        "hub_set": {k: v for k, v in tag.items() if k in ("areas", "release")},
        "hub_set_by": tag.get("by"),
        "hub_set_at": tag.get("at"),
        "suggestion": suggestion,
    }


# ─────────────────────────────────────────────────────────────── the demos
def demos(repo, cfg: dict) -> list:
    """The demos the Hub lists under the product, of the counted types --
    what every PTC person browsing the product sees, GXC videos included
    (the snapshot is the Hub's; a reader without GXC access is given the
    rows without them, `for_reader`)."""
    from backend.repositories.base import AssetQuery
    listed = repo.list(AssetQuery(limit=10 ** 6, umbrella_families=[cfg["product"]],
                                  types=list(cfg["types"]))).items
    return [a for a in listed if not excluded(_get(a, "products") or [], cfg)]


def excluded(products: list[str], cfg: dict) -> bool:
    """Whether every product the demo shows *under this product's umbrella*
    is one the count leaves out (`excluded_products`). Products of other
    umbrellas don't keep a demo in: "Creo Illustrate + Windchill" is a
    Windchill story, not a CAD one. A demo with no products is counted."""
    from backend.services.taxonomy import umbrella_of
    left_out = [p.lower() for p in cfg.get("excluded_products") or []]
    own = [p for p in products if p and umbrella_of(p) == cfg["product"]]
    return bool(left_out) and bool(own) and all(
        any(p.lower().startswith(x) for x in left_out) for p in own)


def load_tags(data_dir: str | None = None) -> dict:
    return _read(_owned(TAGS_FILE + ".json", data_dir), {}) or {}


def load_suggestions(data_dir: str | None = None) -> dict:
    return (_read(_owned(SUGGESTIONS_FILE + ".json", data_dir), {}) or {}).get("items") or {}


def rows(repo, product: str = "Creo", today: date | None = None,
         data_dir: str | None = None) -> tuple[dict, list[dict]]:
    """(settings, a row per demo), as of today, with the Hub's tags and the
    suggestions as they are now."""
    cfg = config(product, data_dir)
    today = today or date.today()
    tags, suggestions = load_tags(data_dir), load_suggestions(data_dir)
    return cfg, [row(a, cfg, today, tags, suggestions) for a in demos(repo, cfg)]


def for_reader(payload: dict, may_see_gxc: bool) -> dict:
    """A snapshot as one reader may see it: without GXC videos unless they
    may see those."""
    if may_see_gxc:
        return payload
    out = dict(payload)
    out["rows"] = [r for r in payload.get("rows") or [] if not r.get("gxc")]
    return out


# ─────────────────────────────────────────────────────────────── tagging
def save_tag(repo, asset, values: dict, actor: str, cfg: dict,
             data_dir: str | None = None) -> dict:
    """Set a demo's capability areas and/or release on the Hub.

    `values` may hold `areas` (a list of the product's area names; null
    goes back to the automatic ones) and `release` (a release name,
    "n/a", or null for automatic). A key left out keeps what it had."""
    entry_changes = {}
    if "areas" in values:
        areas = values["areas"]
        if areas is not None:
            if not isinstance(areas, list):
                raise CoverageError("areas must be a list.")
            names = [a["name"] for a in cfg["areas"]]
            bad = [a for a in areas if a not in names]
            if bad:
                raise CoverageError("Not a capability area of " + cfg["product"] + ": "
                                    + ", ".join(map(str, bad)))
            areas = [a for a in names if a in areas]          # the list's order, once each
        entry_changes["areas"] = areas
    if "release" in values:
        release = values["release"]
        allowed = [r["name"] for r in cfg["releases"]] + [cfg["earlier"], NOT_VERSIONED]
        if release is not None and release not in allowed:
            raise CoverageError(f"Not a release of {cfg['product']}: {release}")
        entry_changes["release"] = release
    if not entry_changes:
        raise CoverageError("Nothing to set: send areas, release or both.")
    key = tag_key(asset)
    path = _owned(TAGS_FILE + ".json", data_dir)
    lock = getattr(repo, "_lock", None)
    with (lock if lock is not None else _NoLock()):
        store = load_tags(data_dir)
        entry = dict(store.get(key) or {})
        for k, v in entry_changes.items():
            if v is None:
                entry.pop(k, None)
            else:
                entry[k] = v
        if any(k in entry for k in ("areas", "release")):
            entry.update(by=actor, at=_now(), title=_get(asset, "title"),
                         id=_get(asset, "id"))
            store[key] = entry
        else:
            store.pop(key, None)
        _write(path, store)
    return store.get(key) or {}


class _NoLock:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def import_suggestions(repo, payload: dict, actor: str, product: str = "Creo",
                       data_dir: str | None = None) -> dict:
    """Keep AI suggestions for the product's demos: {"items": {id: {areas,
    confidence, reason}}, "source": "..."}. Ids the Hub does not list
    under the product, and areas not in its list, are reported and left
    out. Replaces the product's earlier suggestions."""
    cfg = config(product, data_dir)
    items = (payload or {}).get("items")
    if not isinstance(items, dict):
        raise CoverageError("Send {\"items\": {demo id: {areas, confidence, reason}}}.")
    listed = {_get(a, "id") for a in demos(repo, cfg)}
    names = {a["name"] for a in cfg["areas"]}
    kept, unknown_ids, unknown_areas = {}, [], set()
    for asset_id, s in items.items():
        if asset_id not in listed:
            unknown_ids.append(asset_id)
            continue
        areas = [a for a in (s or {}).get("areas") or [] if a in names]
        unknown_areas |= {a for a in (s or {}).get("areas") or [] if a not in names}
        confidence = (s or {}).get("confidence")
        kept[asset_id] = {"areas": areas,
                          "confidence": confidence if confidence in ("High", "Medium", "Low")
                          else "Medium",
                          "reason": str((s or {}).get("reason") or "")[:300]}
    path = _owned(SUGGESTIONS_FILE + ".json", data_dir)
    store = _read(path, {}) or {}
    others = {k: v for k, v in (store.get("items") or {}).items() if k not in listed}
    store["items"] = {**others, **kept}
    store.setdefault("imports", []).append({"product": cfg["product"], "by": actor,
                                            "at": _now(), "count": len(kept),
                                            "source": str((payload or {}).get("source")
                                                          or "")[:200]})
    _write(path, store)
    return {"kept": len(kept), "unknown_ids": sorted(unknown_ids),
            "unknown_areas": sorted(unknown_areas)}


# ─────────────────────────────────────────────────────────────── snapshots
def _slug(product: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", product.lower()).strip("-")


def _snapshot_dir(product: str, data_dir: str | None = None) -> str:
    return _owned(os.path.join(SNAPSHOT_DIR, _slug(product)), data_dir)


def history(product: str = "Creo", data_dir: str | None = None) -> list[str]:
    """The days snapshots were taken, newest first."""
    folder = _snapshot_dir(_product(product), data_dir)
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    days = [n[:-5] for n in names if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", n)]
    return sorted(days, reverse=True)


def load_snapshot(product: str = "Creo", day: str | None = None,
                  data_dir: str | None = None) -> dict | None:
    product = _product(product)
    days = history(product, data_dir)
    if day is None:
        day = days[0] if days else None
    if day is None or day not in days:
        return None
    return _read(os.path.join(_snapshot_dir(product, data_dir), day + ".json"), None)


def take_snapshot(repo, product: str = "Creo", actor: str = "schedule",
                  today: date | None = None, data_dir: str | None = None) -> dict:
    """Count now and keep it as today's snapshot (one per day: a second
    the same day replaces the first). Returns the snapshot."""
    today = today or date.today()
    cfg, out = rows(repo, product, today, data_dir)
    for r in out:
        r.pop("suggestion", None)              # in the review list, not the record
    payload = {
        "product": cfg["product"],
        "as_of": today.isoformat(),
        "taken_at": _now(),
        "taken_by": actor,
        "settings": {k: v for k, v in cfg.items() if k != "customised"},
        "customised": cfg["customised"],
        "rows": out,
    }
    path = os.path.join(_snapshot_dir(cfg["product"], data_dir), today.isoformat() + ".json")
    _write(path, payload)
    log.info("coverage snapshot for %s taken by %s: %d demos", cfg["product"], actor, len(out))
    return payload


def due(product: str = "Creo", today: date | None = None,
        data_dir: str | None = None) -> bool:
    """No snapshot yet in this calendar month."""
    today = today or date.today()
    days = history(product, data_dir)
    return not days or days[0][:7] < today.strftime("%Y-%m")


def tick(repo=None, today: date | None = None, data_dir: str | None = None) -> list[str]:
    """Take this month's snapshot of each product that has none yet.
    Safe to call as often as you like; returns the products done."""
    done = []
    for product in PRODUCTS:
        if not due(product, today, data_dir):
            continue
        if repo is None:
            from backend.deps import build_repo
            repo = build_repo()
        take_snapshot(repo, product, "schedule", today, data_dir)
        done.append(product)
    return done


#: Checked hourly: a month's snapshot is due from its first day, and an app
#: asleep at midnight takes it when it wakes.
TICK_SECONDS = 3600
FIRST_TICK_SECONDS = 300


async def scheduler() -> None:
    """The loop the app starts. Never raises: a bad tick is logged and the
    next one tries again."""
    import asyncio
    await asyncio.sleep(FIRST_TICK_SECONDS)
    while True:
        try:
            await asyncio.to_thread(tick)
        except Exception:                                  # noqa: BLE001
            log.exception("coverage tick failed")
        await asyncio.sleep(TICK_SECONDS)


def summary(payload: dict) -> dict:
    """Counts a snapshot's readers can check the charts against: demos per
    type, per release and per area. The page counts the same from the rows."""
    out = {"demos": len(payload.get("rows") or []), "by_type": {}, "by_release": {},
           "by_area": {}, "by_freshness": {}}
    for r in payload.get("rows") or []:
        out["by_type"][r["type"]] = out["by_type"].get(r["type"], 0) + 1
        rel = r.get("release") or "Unknown"
        out["by_release"][rel] = out["by_release"].get(rel, 0) + 1
        for a in r.get("areas") or ["Not tagged"]:
            out["by_area"][a] = out["by_area"].get(a, 0) + 1
        out["by_freshness"][r["freshness"]] = out["by_freshness"].get(r["freshness"], 0) + 1
    return out


def next_due(today: date | None = None) -> str:
    """The first day of next month: when the next scheduled snapshot is due."""
    today = today or date.today()
    first = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
    return first.isoformat()

