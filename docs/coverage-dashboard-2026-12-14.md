# Dashboard → Coverage (Creo first), 2026-12-14

Elio asked for it in the 2026-12-11 review. The ask was a view, for each Creo capability area,
of what the Hub has released, of which type, how fresh it is, and which Creo release it shows.
The audience is stakeholders such as Brian Thompson. It is built on Liwei's go-ahead of
2026-12-14 ("proceed the best way, make sure it can be changed later"). Elio had not answered the
open questions, so Liwei had PTC Copilot answer them from PTC internal sources on 2026-12-14 and
asked that its answers be taken as the standard (see *Answers from PTC Copilot* below). Every
judgement is still a setting and not code, so Elio can change any of it.

## Where it is

- **Hub → Dashboard → Coverage**, at `#/dashboard/coverage`. It is a third tab beside Library
  (`#/dashboard/library`) and Usage (`#/dashboard/usage`); each tab's address can be shared, and
  the Dashboard itself (sidebar, `#/dashboard`, the old `#/activity`) opens on Library.
- **View Admin only until Elio approves it** (Liwei, 2026-12-14). Every `/api/coverage` call
  needs *View Admin* on top of its own permission (*View Hub activity* to read), and only people
  with *View Admin* see the Coverage link; for anyone else a Coverage link opens Library.
  On production (checked 2026-12-16) *View Admin* means the Administrators group, the
  HUB_ADMIN_EMAILS names and the 12 people in *Report owners* (Nadia Ding among them); PTC
  employees and Partners do not have it. Liwei confirmed on 2026-12-16 that this audience is
  intended, so the team can see it. To open
  it to every PTC employee, remove the router's `VIEW_ADMIN` dependency in
  `backend/routers/coverage.py` and the `view_admin` check in `static/js/hub/activity.js`.
  A reader without *Access GXC videos* gets the rows without GXC videos.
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

Launch dates come from PTC's launch announcements. Creo 2027 uses the planned GA of
2027.2.0.0 (2026-11-04), so it is the current release from that day. The FCS dates in PTC's
Product Release Calendar (CS358303) were not checked: Copilot could not open the calendar data.
Product versions map to their family: 6.0.1.0 → Creo 6.0, 13.4.x → Creo 13.0 (13.4.0.0 is the
first on-premises Creo 13 build), 2027.2.x → Creo 2027. A release with no launch date is credited
only when it is named.

**Capability areas.** The first rule that applies wins:
1. Set on the Hub (the only kind that counts as *reviewed*).
2. The demo's products, mapped to an area.
3. An AI suggestion.
4. Keywords in the title.

A demo may sit in more than one area and then counts in each of them.

The 21 areas follow PTC's Creo packaging headings ("Creo Design Packages and Solution
Capabilities", August 2026) and the MCAD rows of "New Product Management Who To Call"
(2026-11-20). Each area carries its product manager (`owner`), shown in About the data and on the
review editor's checkboxes. Copilot notes the spreadsheet may lag behind role changes.

| Area | Product manager(s) |
|---|---|
| Product Launch | — |
| Core Part Modeling | Martin Neumueller; Darrsan Raveendran (sketcher, feature operations) |
| Assembly Design & Mechanisms | Arnaud Van de Veerdonk |
| Industrial Design & Surfacing | Mark Fischer |
| Sheet Metal & Weld Design | Darrsan Raveendran (sheet metal); Irena Roggeveen (welding) |
| Model-Based Definition & Tolerancing | Michael Fridman |
| Simulation & Analysis | Todd Kraft |
| Generative Design & Optimization | Todd Kraft |
| Behavioral Modeling & Design Exploration | Todd Kraft (BMX); Arnaud Van de Veerdonk (DEX, Options Modeler) |
| Additive Manufacturing | Jose Coronado |
| Subtractive Manufacturing & NC | Jose Coronado |
| Mold, Tooling & Die Design | Jose Coronado |
| Composite Design & Manufacturing | — (not named in the spreadsheet) |
| Routed Systems & Electrical Design | Alex Yaroshenko |
| Multi-CAD Collaboration & Data Exchange | Jon Fobert |
| Visualization & Design Communication | Irena Roggeveen (rendering); Jon Fobert (AR Design Share, 3D PDF) |
| Connected Product Design | Arnaud Van de Veerdonk |
| AI-Assisted Design | Alex Yaroshenko |
| Creo+ Cloud | Mark Fischer (Creo+); Nihal Velpanur (real-time collaboration, licensing) |
| Windchill Integration | Jack Egan |
| Engineering Calculations (Mathcad) | Andrew McGough |

**Freshness.**
- A video is rated by age: Fresh up to 365 days, Aging up to 730, Stale after that.
- A kit is rated by how many releases it is behind the current one: Fresh at 0–1, Aging at
  2–4, Stale after that. With Creo 2027 current, Stale means Creo 9.0 or older: past PTC's
  standard support of 4 years from FCS (Creo 8 on, "Release nomenclature policy -
  cross-segment"). Kit dates are the files' last edit, not when the kit was made.
- No PTC rule says how long a video stays valid, so the video thresholds are Elio's prototype's.
  The FY27 TDD Goals ask for a quarterly review that retires outdated demos.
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

Before AI suggestions, areas came from products for 104 demos, from title words for 238, and 138
had none.

With the AI suggestions for the 21 areas (Claude, 376 demos, 2026-12-14; High 271, Medium 75, Low
30) imported on a local copy: areas from AI for 367 demos, from products for 104, set on the Hub
for 1, none for 8. Freshness: Stale 282, Aging 103, Fresh 71, Not rated 24. Creo 2027 now has 19
videos, 1 LDK and 2 VDKs, since its launch date puts demos from 2026-09-20 on in it. The
suggestions file is `Elio Report/creo-suggestions-2026-12-14-v2.json` (the first file used the
old 15 areas; don't import it).

The release counts differ from the deck for two reasons. The deck had no launch window and no
"n/a". For example, Creo 13.0 has 37 videos here and had 23 in the deck. The deck stays as it
was (Elio).

## Answers from PTC Copilot (2026-12-14)

Liwei asked that Copilot's answers stand in for Elio's. Copilot cited these internal sources.

| Question | Answer | Source Copilot cited |
|---|---|---|
| Launch dates | 4.0 2016-11-15, 5.0 2018-03-19, 6.0 2019-03-19, 7.0 2020-04-14, 8.0 2021-04-28, 9.0 2022-05-04, 10.0 2023-05-16, 11.0 2024-05-08, 12.0 2025-06-04, 13.0 2026-06-10 | PTC launch announcements; FCS not checked (CS358303 calendar data not reachable) |
| Creo 2027 | Planned GA 2026-11-04 for 2027.2.0.0; the CSM NPI says 2026-11-05; marketing launch at PTC NEXT 2026-12-01. It follows Creo 13.4; releases are now named by year | Launch Gate 1 - Creo 2027.2.0.0 Product Release Intent; Creo 2027 NPI for CSMs |
| Version numbers | x.y.z builds belong to their family; 13.4.0.0 is the first on-premises Creo 13 build | Creo 13.4 NPI for CSMs |
| Capability areas | PTC's headings: Multi-CAD, CAID, CAD 2D, CAD 3D, CAM Tooling, CAM Manufacturing, CAE Simulation, with the extensions in each; Copilot proposed the 18 areas used here plus Product Launch, Creo+ Cloud and Windchill Integration | Creo Design Packages and Solution Capabilities (Aug 2026); New Product Management Who To Call |
| AR Design Share, Render Studio, Product Insight | Visualization & Design Communication; Product Insight → Connected Product Design. Mold Analysis is simulation, not tooling | Same packaging deck |
| Mathcad | Part of the CAD segment ("an important part of the CAD segment business", Brian Thompson) | CAD Q4 quarterly recording |
| Reviewers | The product manager of each area (table above) | New Product Management Who To Call |
| Support / freshness | Standard support 4 years from FCS for Creo 8 on; no universal demo expiry; quarterly review and retirement in the FY27 TDD Goals | Release nomenclature policy - cross-segment; FY27 TDD Goals |

## Still open

1. Should Mathcad stay an area on the Creo dashboard (release "n/a"), or get a view of its own
   with Mathcad Prime releases?
2. If review is not finished by Dec 21, is it acceptable to show AI tags marked unreviewed?
3. The FCS dates from the Product Release Calendar, to replace the announcement dates.
4. Composite Design & Manufacturing has no product manager in the spreadsheet.
5. Asset types: only Video, LDK and VDK.

## Changing it

- **Dates, areas, thresholds, own-version or excluded products:** in About the data, use Download
  settings, edit the file, then Upload settings, then Count now (or wait for the 1st).
- **A demo's tag:** use Review tags.
- **New AI suggestions:** in About the data, use Import AI suggestions. The JSON is shaped
  `{"items": {id: {areas, confidence, reason}}}`.
- **Another product:** add its entry to `DEFAULTS` in `coverage.py`, with its release calendar
  and area list. The tab already reads `product` from the API.
