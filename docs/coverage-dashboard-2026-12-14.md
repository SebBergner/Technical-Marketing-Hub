# Dashboard → Coverage (Creo first), 2026-12-14

Elio asked for it in the 2026-12-11 review. The ask was a view, for each Creo capability area,
of what the Hub has released, of which type, how fresh it is, and which Creo release it shows.
The audience is stakeholders such as Brian Thompson. It is built on Liwei's go-ahead of
2026-12-14 ("proceed the best way, make sure it can be changed later"). Elio has not answered the
open questions yet, so every judgement is a setting and not code.

## Where it is

- **Hub → Dashboard → Coverage.** It is a third tab beside Library and Usage. The tab is gated
  on *View Hub activity*, like the rest of the Dashboard: every PTC employee can open it and no
  partner can. A reader without *Access GXC videos* gets the rows without GXC videos.
- **Review tags.** This is a mode of the same tab, gated on the new permission *Tag capability
  areas and releases*. The permission goes to Administrators and Team Member by default, and
  product managers can be added to it on Admin → Users & groups. It lists every demo as it
  stands now. Each row shows what the demo is credited with and why, plus an editor for its
  areas and release.
- **About the data** sits at the bottom of the tab. It explains the rules, the launch dates
  with their sources, and the area definitions. People with *Run sync & migration* also see
  three tools there: download the settings, upload the settings, and import AI suggestions.

## Code

| What | Where |
|---|---|
| Counting rules, settings, tags store, snapshots, monthly tick | `backend/services/coverage.py` |
| API (`/api/coverage`, `/refresh`, `/review`, `/tags/{id}`, `/settings`, `/suggestions`) | `backend/routers/coverage.py` |
| Tab and review editor | `static/js/hub/coverage.js` (wired in `activity.js`), CSS `hub-cov__*` in `hub.css` |
| Permission `tag_coverage` | `backend/access.py` (introduced for Team Member) |
| Admin log entries, category "Coverage" | `backend/admin_log.py` |
| Tests | `tests/test_coverage.py` |

## Data the Hub keeps (`owned/`)

| File | What | Notes |
|---|---|---|
| `coverage_tags.json` | Reviewers' areas and release per demo | Kept on the Hub, never written to SharePoint or Consensus. A Consensus demo is keyed by `consensus:<uuid>`, any other demo by its Hub id. |
| `coverage_suggestions.json` | Imported AI suggestions | Replaced per product on import. |
| `coverage_settings.json` | Overrides of `DEFAULTS`, whole keys per product | A key set to null goes back to the default. |
| `coverage/<product>/<YYYY-MM-DD>.json` | Snapshots, one per day taken | The schedule takes one on the first day of a month that has none. Renames leave these files alone. |

## Rules (defaults; all in settings)

**Which demos.** The Hub's Creo videos, LDKs and VDKs, except those whose Creo-umbrella
products are all in `excluded_products`: Creo Illustrate, Creo View, Creo Elements/Direct.
Elio, 2026-12-14: "For the CAD segment it should only be Creo, Creo Parametric and Mathcad".
A demo that also shows Creo Parametric (or any other counted Creo product) stays in. Products of
other umbrellas don't keep a demo in, so "Creo Illustrate + Windchill" is left out.

**Release.** The first rule that applies wins:
1. Set on the Hub.
2. "n/a" when the demo shows only products with releases of their own (`own_versions`).
   After the exclusion above, in practice this is Mathcad.
3. The Product Version column.
4. A version named in the title.
5. The release current on the publish date. A date up to 45 days before a launch counts for the
   coming release. A date within 45 days of any launch is Low confidence, a mid-cycle date is
   Medium, and every rule above this one is High.

Creo 2027 has no launch date, so it is credited only when it is named.

**Capability areas.** The first rule that applies wins:
1. Set on the Hub (the only kind that counts as *reviewed*).
2. The demo's products, mapped to an area.
3. An AI suggestion.
4. Keywords in the title.

A demo may sit in more than one area and then counts in each of them.

**Freshness.**
- A video is rated by age: Fresh up to 365 days, Aging up to 730, Stale after that.
- A kit is rated by how many releases it is behind the current one: Fresh at 0–1, Aging at
  2–3, Stale after that. Kit dates are the files' last edit, not when the kit was made.
- A demo marked Still current is Fresh while the mark lasts. A kit with no Creo release is
  "Not rated".
- An area takes the status of its freshest demo.

## Numbers on the 2026-12-11 production data (copy, measured 2026-12-14)

There are 480 Creo demos. The 2026-12-11 deck counted 507: the 27 left out show only Creo
Illustrate or Creo View (20), or those plus Windchill or Arbortext products (7).

Release basis:

| Basis | Demos |
|---|---|
| Product Version | 218 |
| Publish date | 202 |
| n/a (all Mathcad) | 43 |
| Title | 17 |

Before AI suggestions, areas came from products for 104 demos, from title words for 197, and 179
had none.

The release counts differ from the deck for two reasons. The deck had no launch window and no
"n/a". For example, Creo 13.0 has 37 videos here and had 23 in the deck. The deck stays as it
was (Elio).

## Open with Elio (see the 2026-12-11 discussion)

1. Answered 2026-12-14: the CAD segment is Creo, Creo Parametric and Mathcad. Still open:
   should Mathcad stay an area on the Creo dashboard (release "n/a"), or get a dashboard of its
   own with Mathcad Prime releases?
2. Who owns the capability area list? At what granularity? Can a demo be in several areas? Is
   Product Launch an area?
3. Which PMs review, and which areas does each one cover? Each needs *Tag capability areas and
   releases*.
4. The launch dates. Creo 7, 8 and 11 differ from Elio's dates. Creo 4.0 has two dates, and
   Creo 2027 has none.
5. If review is not finished by Dec 21, is it acceptable to show AI tags marked unreviewed?
6. The freshness thresholds, and kits rated by releases behind.
7. Asset types: only Video, LDK and VDK.

## Changing it after Elio answers

- **Dates, areas, thresholds, own-version or excluded products:** in About the data, use Download
  settings, edit the file, then Upload settings, then Count now (or wait for the 1st).
- **A demo's tag:** use Review tags.
- **New AI suggestions:** in About the data, use Import AI suggestions. The JSON is shaped
  `{"items": {id: {areas, confidence, reason}}}`.
- **Another product:** add its entry to `DEFAULTS` in `coverage.py`, with its release calendar
  and area list. The tab already reads `product` from the API.
