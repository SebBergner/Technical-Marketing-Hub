# Linking SharePoint videos to a multi-video Consensus demo (discussion, 2026-12-01)

Status: **discussion only, nothing built.** Liwei discusses the PTC NEXT Fall 2026 case with
Elio on 2026-12-02. Until then the 17 uploaded videos stay unlinked: the SharePoint copies and
the Consensus Spotlights are both listed.

## The problem

Today one linked video hides its Consensus demo (`services/consensus_link.py`): the demo leaves
the catalogue and its old Hub link opens that video. That is right for a single-video demo and
wrong for a playlist. Linking "Creo - Working Your Way" to the Creo 2027 Demonstration Spotlight
would hide the whole Spotlight, and its other four videos would lose their way in.

## Rule agreed in discussion (Liwei, 2026-12-01)

1. A Consensus demo leaves the Hub only when **every** video in it is linked to a SharePoint
   video. A single-video demo is the case n = 1, so today's behaviour for those is unchanged.
2. Once hidden, the demo's old Hub link opens the **first** video of the playlist (its own
   page); no special page.
3. Until then both are listed: the Spotlight and the linked SharePoint videos. The Spotlight
   shows its progress (e.g. "3 of 5 videos on SharePoint"); Admin → Consensus links counts by
   video.
4. A linked video's page offers its Spotlight (as today: Create DemoBoard from the uuid).

Not decided: how the link records which chapter a video is (see the probe below), and what
happens if Consensus later adds or removes a chapter after the demo was hidden.

## Can the Hub read which videos a demo holds? Yes (probe 2026-12-01, read-only)

The V1 reports endpoint `POST /api/reports/v1.0/demosDetails`, which the Hub's V1 credentials
already reach, returns for every **published** demo:

- `single`: `mainVideo` {`videoUuid`, `duration`};
- `standard` (playlist): `features`, one per chapter, in order, each with `name`,
  `longVideoUuid`, `longVideoDuration` (and optionally `shortVideoUuid` / `shortVideoDuration`);
- `advanced`: whole demos nested under `subDemos`.

`demo/search` (what the sync uses today) has no chapter list: `tours` is empty and
`previewThumbs` always holds four pictures, whatever the demo.

Measured: 686 published demos in 14 pages (page size 50; the endpoint refuses 100). The seven
Fall 2026 Spotlights:

| Spotlight | Type | Chapters (video uuid prefix, seconds) |
|---|---|---|
| Creo | standard | Creo 2027.2 Top Enhancements (32ab6d99, 213.6); AI Understands Engineering Context (c9efa572, 215.6); Engineering With Confidence (f24d17ba, 214.5); Accelerating Innovation (1199b4db, 173.0); Working Your Way (70cdbd81, 138.1) |
| Codebeamer | standard | AI Overview (559aaeba, 343.3); Streams (c870f03e, 258.8); Enterprise Scale Innovation (23b60be5, 251.3) |
| Windchill | standard | Master Outcomes not Interfaces (114e0302, 194.9); Extend & Enrich the Digital Thread (ff356cc6, 232.1); Product Aware AI (ffbdc628, 198.4) |
| IPE and PTC Ignition | standard | IPE - Codebeamer and Windchill Connectivity (bcef3938, 194.5); PTC Ignition (d21b1c90, 137.8) |
| PTC Jetstream | single | 432fba01, 241.5 |
| ServiceMax | single | 93b35917, 283.1 |
| PTC Orbit | single | 2046548b, 380.6 |

Every duration matches the uploaded file to the second. "Customize Without Compromise
(Extension Framework)" is in none of them. The separate "PTC Ignition" demo (Tim Giles,
2026-11-16, single, 300.3 s) is a different video from the 137.8 s chapter.

So the count of videos per demo, and each chapter's own video uuid, can come from Consensus
itself; no person needs to say "all linked". Full mapping of the 17:
`docs/PTC-NEXT-Fall-2026_consensus-map_2026-12-01.csv`.

## Open for the build (after the Elio discussion)

- Read `demosDetails` during the Consensus sync (14 more calls) and keep each demo's chapters.
- Link to a chapter (the video uuid) or to the demo uuid plus a position? Chapter uuids make
  "all linked" exact and survive reordering.
- Published demos only: a draft playlist has no chapters to count until it is published.
