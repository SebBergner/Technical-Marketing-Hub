# docs/ index

Month-end inventory of `docs/`, written 2026-11-28. One line per file: date, what it is, and
whether it is **current**, **reference** (still true, consulted when needed), **historical**
(a record of something finished) or **superseded** (replaced; says by what).

New here? Read [`HUB-HANDBOOK.md`](HUB-HANDBOOK.md) first. It summarises the Hub as it stands
and points back into the documents below.

Dates are the date in the file's title or first lines; "edited" is the file's last change on
disk or in git. **T** = tracked in git; everything else is a local, untracked file.
Moves into `archive/` were made with plain `mv` on 2026-11-28; nothing was deleted.

## Start here

| File | Date | What | Status |
|---|---|---|---|
| [HUB-HANDBOOK.md](HUB-HANDBOOK.md) | 2026-11-28 | What the Hub is, how it runs, where to look, open items | current |
| [INDEX.md](INDEX.md) | 2026-11-28 | This file | current |

## Status and handover

| File | Date | What | Status |
|---|---|---|---|
| [HANDOVER-DEVELOPMENT.md](HANDOVER-DEVELOPMENT.md) **T** | 2026-09-03, edited 2026-11-28 | Developer handover: rules (§1), data flow, code map, front-end contract, integrations | reference. Its "Changes since 2026-10-15" and §1–§3, §6–§8 hold; its own note says §4 front-end, §5.5 and most of §9 describe September code. `index.html`, `hub-ui.js` and companion list corrected 2026-11-28 |
| [HANDOVER-DEPLOYMENT.md](HANDOVER-DEPLOYMENT.md) **T** | 2026-10-30, updated 2026-11-28 | Slots, Azure resources, settings, data, permissions, credentials, rollback | current; stale points (pinning, lock, backup, CI verify, AUTH_MODE, partners, GXC switch) corrected 2026-11-28 |
| [ARCHITECTURE.md](ARCHITECTURE.md) **T** | rev. 7 2026-08-26, edited 2026-11-28 | Long-form record of every design decision and its measurements (incl. 1-worker decision 2026-11-24) | reference |
| [BACKLOG.md](BACKLOG.md) **T** | 2026-11-18 | The backlog (Chinese), incl. the "11/17 周会之后" section | current up to 2026-11-18; work since then is in `optimization-plan-2026-11-26.md` |
| [HANDOVER-2026-11-03.md](HANDOVER-2026-11-03.md) **T** | 2026-11-03 | Session handover (Chinese): B10, D16, D17, IoT/AR sheet check | superseded by BACKLOG (11-18) and later status; kept in place (tracked) |
| [HANDOVER-view-overlap-bugs-2026-11-17.md](HANDOVER-view-overlap-bugs-2026-11-17.md) | 2026-11-17 | Handover: two full pages on screen at once | historical: fixed in `bcce27b` ("One list of full pages"). Kept in place: BACKLOG links it |
| [HANDOVER-meeting-2026-11-17-changes.md](HANDOVER-meeting-2026-11-17-changes.md) | 2026-11-17 | Handover: changes from the 11/17 weekly meeting | historical: done in `8620cfd`, `be2214f`, `fba010f`, `0dc4062`, `3cc44bb`. Kept in place: BACKLOG links it |
| [hub-user-walkthrough-2026-11-05.md](hub-user-walkthrough-2026-11-05.md) | 2026-11-05 | Walkthrough of staging v176 as a user; code and data findings | historical: code items done as BACKLOG D19; data findings partly still open. Kept in place: BACKLOG links it |

## Deployment and operations

| File | Date | What | Status |
|---|---|---|---|
| [SWAP-CHECKLIST.md](SWAP-CHECKLIST.md) **T** | 2026-11-05 | Step-by-step staging → production swap | current procedure; version numbers inside are from the 11-05 swap |
| [GUIDE-zh-push-and-deploy.md](GUIDE-zh-push-and-deploy.md) **T** | 2026-09-03, note 2026-10-30 | Push and deploy by hand, in Chinese | partly superseded: its 10-30 banner says HANDOVER-DEPLOYMENT wins where they differ |
| [deploying.md](deploying.md) **T** | edited 2026-10-30 | What each Azure setting does | reference; its banner says parts predate SSO and the staging slot |
| [stress-test-2026-11-06.md](stress-test-2026-11-06.md) | 2026-11-04 to 11-05 | Speed and concurrency measurements, D18 changes, production readiness check | historical, still cited by the database plan and SWAP-CHECKLIST |
| [optimization-plan-2026-11-26.md](optimization-plan-2026-11-26.md) | 2026-11-26, edited 2026-11-28 | Platform optimization plan (Waves 1–3), findings B1–B9 | current; Waves 1–3 merged and pushed 2026-11-28 (staging v2026.3.230). Still edited by the optimization session; never moved |
| [database-migration-plan-2026-11-22.md](database-migration-plan-2026-11-22.md) | 2026-11-22 (v3) | JSON files → PostgreSQL proposal; production facts from the portal | current proposal, not started; §1.2 refreshed 2026-11-28 (SQL layer removed, P1v3, 1 worker) |
| [ui-preview-2026-11-28/](ui-preview-2026-11-28/changes.md) | 2026-11-28 | Before/after screenshots + `changes.md` for the Hub UI pass (WS-L) | current; never moved |
| [ui-preview-2026-11-29/](ui-preview-2026-11-29/changes.md) | 2026-11-28 | Before/after screenshots + `changes.md` for the small-fixes pass (WS-M) | current; the WS-M session is still writing here; never moved |

## Security and access

| File | Date | What | Status |
|---|---|---|---|
| [A9-view-as-plan.md](A9-view-as-plan.md) **T** | 2026-11-16 | Development plan for "View the Hub as a group" | historical: built in `569e776`, `7c66647` (`backend/view_as.py`) |
| [HANDOVER-A9-view-as-2026-11-16.md](HANDOVER-A9-view-as-2026-11-16.md) **T** | 2026-11-16 | Handover for writing the A9 plan | superseded by `A9-view-as-plan.md` and the code |
| [A9-permission-test-demos-2026-11-18.md](A9-permission-test-demos-2026-11-18.md) | 2026-11-18 | 14 test demos, one per access case, with expected results | reference; all 14 passed 2026-11-18 (memory note 2026-11-24); two questions for Elio/Seb still open |
| [production-permissions-after-swap.md](production-permissions-after-swap.md) | 2026-10-30 | Which group holds which permission on production after the 10/30 code | historical; kept in place (SWAP-CHECKLIST and HANDOVER-2026-11-03 link it). A 2026-11-28 note there lists the two permissions added since (14 in code) |

## Search

| File | Date | What | Status |
|---|---|---|---|
| [search-api.md](search-api.md) **T** | 2026-11-17 | `GET /api/v1/search` contract for other programs (Growth OS) | current |
| [email-search-api-2026-11-19.md](email-search-api-2026-11-19.md) | 2026-11-19, edited 11-23 | Draft email to Elio, Spatial and Search teams about the API | current; waiting on replies |
| [search-terms-review-2026-11-24.md](search-terms-review-2026-11-24.md) | 2026-11-24 | The 34 built-in search-term groups, for Elio and Neal to review | current; waiting on review |

## Migration (Brightcove, GXC, IoT/AR, Consensus)

| File | Date | What | Status |
|---|---|---|---|
| [brightcove-migration-plan.md](brightcove-migration-plan.md) **T** | 2026-09-28 | Brief for the Brightcove Gallery → SharePoint migration (`/migration`) | reference; the migration ran (see next line) |
| [migration-sheets-2026-11-12.md](migration-sheets-2026-11-12.md) | 2026-11-12 | Which sheet did what: the three migrations, overlaps, the Lamborghini duplicate | reference. Its "Open" items: Lamborghini duplicate archived 2026-11-24; the 3 V29 rows parked by Liwei (memory note 2026-11-24) |
| [iot-ar-migration-2026-11-04/](iot-ar-migration-2026-11-04/report.md) | 2026-11-04 | IoT/AR sheet check (`report.md`, `run.csv`, `rows.csv`, corrected xlsx) and `staging-check.md` | historical: 135 videos migrated 2026-11-04. Kept in place: BACKLOG and `scripts/check_iot_sheet.py` refer to it |
| [archive-test-2026-10-30.md](archive-test-2026-10-30.md) | 2026-10-30 | Archive and restore test on staging (Chinese) | historical; kept in place (BACKLOG links it) |
| [consensus-migration-notes.md](consensus-migration-notes.md) **T** | 2026-09-30 | Consensus → SharePoint migration: facts and blockers | reference; discussion only, nothing built |
| [hub-upload-notes.md](hub-upload-notes.md) **T** | 2026-10-01 | Design notes for uploading through the Hub | superseded by Create New Demo (`/api/uploads`, shipped by 2026-10-16) |
| [download-kit-zip-notes.md](download-kit-zip-notes.md) **T** | 2026-10-01 | Download Kit as one zip: feasibility | reference; not built, awaiting Seb/Elio |
| [demo-request-list.md](demo-request-list.md) **T** | 2026-09-01 | Column spec of the SharePoint "Demo Requests" list | reference; the list gained choices later (VDK, Other, distribution channels, 2026-11-08/09 per memory) not written here |

## Meetings, emails, presentations

| File | Date | What | Status |
|---|---|---|---|
| [announcement-internal-trial.md](announcement-internal-trial.md) **T** | 2026-09-23 | Email template inviting the team to the internal trial | historical (the trial is over: production has had SSO since 2026-10-04 and was opened to PTC in October, per memory notes 2026-10-04 and 2026-10-30) |
| [workshop-hub-talk.md](workshop-hub-talk.md) | 2026-10-16 | Talk outline: Hub strategy for the TDD team workshop | historical; kept in place (HANDOVER-2026-11-03 names it) |
| Hub-Strategy-FY27-Summit.pptx | 2026-10-19 | Slides "TDD FY27 Team Summit – October 2026: Technical Marketing Hub" | historical record |
| [usage-contest-2026-11-06.md](usage-contest-2026-11-06.md) | 2026-11-06 | Usage contest results from production usage events | historical record |
| [email-serge-usage-contest-2026-11-06.md](email-serge-usage-contest-2026-11-06.md) | 2026-11-06 | Email to Serge with the contest results | historical record |

## Data sheets

| File | Date | What | Status |
|---|---|---|---|
| Hub-usage-contest-2026-11-06.xlsx | 2026-11-06 | Workbook attached to the contest email | historical; kept beside the email that names it |
| GXC_Migration_V1_Hub-ready_v2.xlsx | 2026-10-30 | Corrected GXC sheet (113 GXC + 78 usual), later split in two for the run | historical; kept in place (named by `archive/gxc-migration-check-2026-10-30.md` and HANDOVER-2026-11-03) |
| AI-Portfolio-Clips_bulk-sheet_2026-11-25.csv | 2026-11-25, edited 11-26 | Seb's 34 AI Portfolio clips for Multi-video upload | current; recent, not moved. Lacks the Narrated audio / Product version columns since the 11-27 redesign (memory note 2026-11-26) |

## Deleted

`new 1.txt` and `new 12.txt` (2026-10-30 scratch notes) were deleted on 2026-11-28 at Liwei's request.

## archive/

Moved 2026-11-28. Untracked; nothing linked them by file name.

| File | Date | What | Why archived |
|---|---|---|---|
| [archive/release-check-2026-10-29.md](archive/release-check-2026-10-29.md) | 2026-10-29 | Pre-release check (Chinese) | superseded by SWAP-CHECKLIST (11-05) and the swaps since |
| [archive/meeting-2026-10-30-update.md](archive/meeting-2026-10-30-update.md) | 2026-10-30 | Update for Elio and Seb before the first big swap | superseded: the swap it prepared happened (2026-11-05) |
| [archive/patch-notes-2026-10-16.md](archive/patch-notes-2026-10-16.md) | 2026-10-16 | Release notes for the 10-16 release | historical; later releases are in BACKLOG |
| [archive/hub-updates-2026-11-06-to-11-08.md](archive/hub-updates-2026-11-06-to-11-08.md) | 2026-11-08 | Update list after the usage contest | historical; swapped to production 2026-11-08/09 (memory note 2026-11-08) |
| [archive/cad-product-cleanup-2026-11-10.md](archive/cad-product-cleanup-2026-11-10.md) | 2026-11-10 | Dry run: 244 CAD datasets → Creo Parametric, 12 Division MOCKUP to `_Archive` | done 2026-11-10 (memory note 2026-11-08, "11/10" entries) |
| [archive/gxc-migration-check-2026-10-30.md](archive/gxc-migration-check-2026-10-30.md) | 2026-10-30 | Check of Christine's GXC sheet | done: migrated 2026-11-01 (`migration-sheets-2026-11-12.md`) |
| archive/GXC_Migration_V1_Hub-ready.xlsx | 2026-10-30 | First corrected GXC sheet | superseded by `GXC_Migration_V1_Hub-ready_v2.xlsx` |
| archive/GXC_Migration_V1_GXC-only.xlsx | 2026-10-30 | GXC tab of v2, 113 rows | run 2026-11-01 (migration 2a) |
| archive/GXC_Migration_V1_Usual-only.xlsx | 2026-10-31 | Usual tab of v2, 78 rows | run 2026-11-01 (migration 2b) |
| archive/Iot & AR Migration.xlsx | 2026-11-04 | Christine's original IoT/AR sheet | superseded by the corrected copy in `iot-ar-migration-2026-11-04/`, which was run |

Not moved although finished, because a tracked doc or script names them: the two 11-17
handovers, `archive-test-2026-10-30.md`, `hub-user-walkthrough-2026-11-05.md`,
`iot-ar-migration-2026-11-04/`, `production-permissions-after-swap.md`,
`workshop-hub-talk.md`, `stress-test-2026-11-06.md`, `GXC_Migration_V1_Hub-ready_v2.xlsx`,
`Hub-usage-contest-2026-11-06.xlsx`. Tracked files were not moved either.

Note: HANDOVER-2026-11-03 lists glob patterns of local files never to commit
(`docs/release-check-*`, `docs/meeting-*`, `docs/patch-notes-*`, `docs/gxc-migration-check-*`,
`docs/*.xlsx`, ...). The archived copies no longer match those patterns, so they still must
not be committed: `release-check`, `meeting` and `gxc-migration-check` hold internal names and
titles.
