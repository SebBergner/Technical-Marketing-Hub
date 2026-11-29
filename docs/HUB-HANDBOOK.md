# Technical Marketing Hub — handbook

Written 2026-11-28 for a new developer, or for Seb and Elio, who need to know what the Hub is
today and where to look. It summarises; the documents it cites hold the detail.

**How to read the sources.** Every statement names where it comes from:

- `path:line` or `path` — the code on branch `liwei-backend-dev` as read on 2026-11-28
  (commit `5fcd60b` plus uncommitted work by other sessions).
- `docs/<file>` with a date — a document in this folder. [INDEX.md](INDEX.md) says which are current.
- *(session notes, date)* — Claude's working notes for this project, kept outside the repo
  (Liwei's machine). Used only where no repo document says it; treat them as the weakest source.

Where sources disagree, §10 lists the disagreement instead of picking a side.

---

## 1. What the Hub is

- One searchable home for PTC Technical Demo Development content — videos, Live and Virtual
  Demo Kits (LDK, VDK), virtual machines, CAD datasets. It is an **index and dispatcher**: it
  does not store content. SharePoint stays the system of record; Consensus stays an external
  share mechanism. (`README.md`, opening lines)
- Production: `https://tmh.ptcxc.com`. Staging: `https://dev-tmh.ptcxc.com`.
  (`docs/HANDOVER-DEPLOYMENT.md` §1, 2026-10-30)
- Code: GitHub `SebBergner/Technical-Marketing-Hub`, branch `liwei-backend-dev` for work,
  `main` deploys. (`docs/HANDOVER-DEPLOYMENT.md` §2)
- People: Liwei Chen is the sole developer and the only one who swaps to production; Seb
  (Sebastian Bergner) and Elio (Elio Nicolosi) are the product owners the open questions go to;
  Serge Romano drove adoption (usage contest, CK presentation). (`docs/HANDOVER-2026-11-03.md`
  rules; `docs/usage-contest-2026-11-06.md`; *(session notes, 2026-11-08)*)
- Versions on 2026-11-28: production **v2026.3.211** (since 2026-11-13), staging **v2026.3.230**.
  Production lags on purpose; Liwei swaps once staging is stable. *(session notes, 2026-11-24 and
  2026-11-28)*. Always check `/api/version`, which is public (`app.py:313`).
- Staging v2026.3.230 already contains Waves 1–3 of `docs/optimization-plan-2026-11-26.md`
  (data safety, connections, security/CI, front-end delivery, structure and UI passes), all
  merged and pushed on 2026-11-28. This handbook describes that state. Production v211 has
  none of it until the next swap. *(session notes, 2026-11-28; confirmed by the lead session the
  same day)*

---

## 2. Architecture

### 2.1 Back end

- **FastAPI** app in `app.py`; it includes the routers in `backend/routers/` (`app.py:125-149`)
  and serves four pages of its own: `/` (the Hub, `index.html`), `/admin`, `/content-health`,
  `/migration` (`app.py:226-333`).
- Layers:
  - `backend/routers/` — REST endpoints (assets, search_api, admin, content_health, migration,
    uploads, requests, graph sync, consensus, me, …).
  - `backend/services/` — logic without HTTP (search terms, content review, product fix,
    migration jobs, uploads, usage, value index, …).
  - `backend/repositories/` — `base.py` (the interface) and `json_repo.py`. JSON files are the
    **only** storage: the SQL repository was removed on 2026-11-28 (`README.md` "Storage backend";
    commit `b4bd1ee`). A move to PostgreSQL is a proposal, not started
    (`docs/database-migration-plan-2026-11-22.md`, v3).
  - `backend/integrations/` — `graph/` (SharePoint), `consensus*.py`, `brightcove.py`.
  - Cross-cutting modules at `backend/`: `access.py` (permissions), `auth.py` and `oidc.py`
    (sign-in), `csrf.py`, `file_safety.py` (atomic writes and cross-process locks),
    `auto_sync.py`, `health.py`, `view_as.py`, `admin_log.py`, `api_tokens.py`.
- Server: gunicorn with uvicorn workers, startup command
  `gunicorn --bind=0.0.0.0 --timeout 600 -k uvicorn.workers.UvicornWorker app:app`, no `-w`, so
  **one worker per slot**; decision 2026-11-24: stay on 1 worker, revisit on sustained CPU above
  70 % (`docs/ARCHITECTURE.md`, section with "Decision (2026-11-24)", around line 987).
  App Service plan `ASP-tddagent-b60f`, P1v3, 1 instance, shared by both slots
  (`docs/database-migration-plan-2026-11-22.md`, v3 table).

### 2.2 Front end

- `index.html` plus ES modules in `static/js/hub/` (one per feature: `search.js`, `detail.js`,
  `cards.js`, `filters.js`, `views.js`, `bulk.js`, …), **no build step**
  (`docs/HANDOVER-DEVELOPMENT.md`, "Front end: ES modules, no build step").
- Shared helpers `static/js/shared/{dom,http,dates,dialog,toast}.js` and shared styles
  `static/css/base.css` (added 2026-11-28 by the optimization work, *(session notes,
  2026-11-28)*; files present in `static/`).
- Admin pages: `static/admin.html` + `static/js/admin/`, `static/content-health.html` +
  `static/js/content-health/`, `static/migration.html` + `static/migration.js`.
- Static files under `/static/v<build>/…` are cached as immutable; plain `/static/…` is
  revalidated (`app.py`, comment above `app.mount("/static", …)`; `backend/static_delivery.py`).

### 2.3 Data: the mirror / owned split

This is the rule that must not be broken (`README.md` "The one rule…";
`docs/HANDOVER-DEVELOPMENT.md` §1.1):

```
DATA_DIR/
  mirror/   copies of SharePoint and Consensus — a sync replaces them wholesale
  owned/    what only the Hub knows — a sync must never touch it
```

- `owned/` holds groups and permissions, Admin log, feedback, archive marks, metadata edits,
  Related picks, Featured, the Consensus licence list, API tokens and usage history; it is
  **the thing to back up** (`docs/HANDOVER-DEPLOYMENT.md` §4).
- `owned/identity.json` pins each demo's stable id to its source item; lose it and every shared
  link breaks (`README.md`).
- A sync may not shrink a source below **85 %** of what the mirror holds (`SYNC_SHRINK_FLOOR`,
  `backend/config.py:40-47`); a real large cleanup needs that setting lowered for one run.
- `DATA_DIR` is `/mnt/data` on Azure, an Azure Files mount named
  `TechnicalMarketingHubFileStorage`, kept per slot as a slot setting; production uses share
  `portaldata`, staging `portaldatastaging` (`docs/HANDOVER-DEPLOYMENT.md` §1, §3). Locally it
  defaults to `data/runtime/` (`backend/config.py:53`). **Nothing in it crosses a swap.**
- `/health` returns 503 unless `DATA_DIR` exists and `owned/` can be read (`backend/health.py`,
  `app.py:302`).
- Production data size on 2026-11-22: share 0.02 GiB, `owned/` about 2.2 MiB in 37 files
  (`docs/database-migration-plan-2026-11-22.md`, v3).

---

## 3. Environments, deploy and swap

| | Local | Staging | Production |
|---|---|---|---|
| URL | `http://127.0.0.1:8000` | `https://dev-tmh.ptcxc.com` | `https://tmh.ptcxc.com` |
| Sign-in | off by default (`AUTH_MODE=disabled`) | OIDC, Entra app `ptc-tmh-dev` (client id starts `5cc8e937`) | OIDC, `ptc-tmh-prod` (`c965ef60`) |
| Data | `data/runtime/` | share `portaldatastaging` | share `portaldata` |
| Hub Tasks list | — | off | on |

Sources: `docs/HANDOVER-DEPLOYMENT.md` §1; `README.md` "Run it"; `backend/config.py:133`.

**Local.** `pip install -r requirements.txt`, then
`python -m uvicorn app:app --reload --port 8000` (`README.md`). Settings come from `.env` at
the repo root (`backend/config.py:25-30`); without credentials every integration runs on its
stub. Local Python is 3.12, Azure and CI 3.13 (`docs/HANDOVER-DEPLOYMENT.md` §2). Without
sign-in the local user is a development principal with every permission except View Admin and
Manage users & groups, so the local Admin page needs a real sign-in (`backend/auth.py:188`,
`backend/access.py:154`; *(session notes, 2026-10-06)*).

**How a change ships** (`docs/HANDOVER-DEPLOYMENT.md` §2; `.github/workflows/main_technical-marketing-hub.yml`):

1. Commit on `liwei-backend-dev`; push it **and** `main`:
   `git push origin HEAD:liwei-backend-dev HEAD:main`. Pushing the branch alone deploys nothing.
2. GitHub Actions on every push to `main`: install pinned requirements, write the run number to
   `BUILD_NUMBER`, **run the test suite** (a failure stops the deploy), deploy to app
   `Technical-Marketing-Hub`, slot **`staging`**.
3. A `verify` job then polls staging's `/api/version` and runs the smoke test. GitHub's runners
   get HTTP 403 from staging (App Service access restrictions), so it warns and skips the smoke
   test; that is expected (workflow, comments around the verify job; *(session notes,
   2026-11-28)*).
4. The version is `v<VERSION file>.<run number>`, e.g. `v2026.3.230` (`backend/version.py`,
   `VERSION` = `2026.3`).

**After a push** poll `https://dev-tmh.ptcxc.com/api/version` until it shows the new number,
then check without signing in: `/` → 302, `/api/assets` → 401, `/login` → Entra with staging's
client id (`docs/HANDOVER-DEPLOYMENT.md` §2). Then run the smoke test from a PTC machine (§7).

**Swap to production** — Azure Portal → Deployment slots → Swap, by Liwei only, following
`docs/SWAP-CHECKLIST.md`. Settings marked "slot setting" stay with their slot; everything else
moves with the code. After a swap staging runs the old code: re-run the last deploy
(`docs/HANDOVER-DEPLOYMENT.md` §2–§3). Each slot keeps its own `owned/` data, so groups,
tokens, Featured, Report owners and the like are set per slot (`docs/SWAP-CHECKLIST.md`).
Rollback right after a swap is another swap (`docs/HANDOVER-DEPLOYMENT.md` §7).

**Team working rules** (`docs/HANDOVER-2026-11-03.md`, "工作规则"; still applied 2026-11-28 per
*(session notes)*): push to staging only when Liwei says so; never prompt a swap; ask open
questions before coding; staging, production and SharePoint are read-only for assistants unless
Liwei says otherwise; fix a migration sheet, not the importer; numbers need a date and a source.

---

## 4. Sign-in and permissions

### 4.1 Sign-in

- `AUTH_MODE=oidc` on both slots: the app signs people in itself (`backend/oidc.py`: `/login`,
  `/auth/callback`, `/logout`). `easyauth` mode exists in code but is not used
  (`backend/config.py:126-133`; `docs/HANDOVER-DEPLOYMENT.md` §1).
- Since 2026-11-26 the app **refuses to start** on App Service unless `AUTH_MODE` is `oidc` or
  `easyauth`; `AUTH_ALLOW_DISABLED_ON_AZURE` is a minutes-only escape hatch
  (`backend/config.py:134-140`, `backend/auth.py:489`).
- `oidc.require_sign_in` denies by default; open without sign-in: `/health`, `/api/version` and
  the login routes (`backend/oidc.py:355`; `docs/HANDOVER-DEPLOYMENT.md` §5).
- Sessions: 12 h idle, 24 h absolute (`backend/config.py:196-201`). Writes are accepted only
  from the Hub's own pages (CSRF check, `backend/csrf.py`, 2026-11-26).

### 4.2 Permissions (RBAC)

Defined in code, `backend/access.py:72-85`; groups and members are edited on Admin → Users &
groups, per slot. 14 permissions today:

| Group heading | Permission (label) | Internal id |
|---|---|---|
| Viewing | View the Hub; Preview files; Download files | `view_hub`, `preview`, `download` |
| | Access PTC Only content; Access GXC videos; View Hub activity | `access_internal`, `view_gxc`, `view_reports` |
| | Preview the Value Roadmap | `view_value_roadmap` |
| Contributing | Create new demo; Request new asset (hidden) | `upload_content`, `create_demo` |
| Maintaining | Maintain content | `maintain_content` |
| Administration | View Admin; Manage the Home page; Manage users & groups; Run sync & migration | `view_admin`, `manage_home`, `manage_users`, `run_sync` |

Watch the names: the id `create_demo` is **Request new asset** and `upload_content` is
**Create new demo** (`backend/access.py`, labels block).

- Built-in groups: **Administrators**, **PTC employees** (automatic for member accounts),
  **Partners** (automatic for guests) (`backend/access.py:151, 188`). The team's group is
  **Team Member**, matched by that name (`access.TEAM`).
- Permanent administrators come from the app setting `HUB_ADMIN_EMAILS`; this is what prevents
  a lockout (`docs/HANDOVER-DEPLOYMENT.md` §3).
- Partners are capped at `PARTNER_ALLOWED` = view, preview, download, request new asset
  (`backend/access.py:162`), and the New Asset Inquiry itself refuses partners since 2026-11-08
  (`backend/routers/requests.py:60`). Partners are never named in usage data
  (`docs/HANDOVER-DEPLOYMENT.md` §5; *(session notes, 2026-10-09)*).
- Retired permission ids saved in `access.json` are read as their replacement (`access.MERGED`).
- **API tokens** (`tmh_<id>_<secret>`): made on Admin → Users & groups → API tokens; hold only
  non-administrative permissions, never GXC; only their SHA-256 is stored
  (`docs/search-api.md`; `docs/HANDOVER-DEPLOYMENT.md` §5–§6).
- **View as a group**: an administrator can preview the Hub as a group, read-only
  (`backend/view_as.py`; `docs/A9-view-as-plan.md`).

### 4.3 Restricted content

- **PTC Only**: the card shows to everyone; files open only with Access PTC Only content. A demo
  is PTC Only when marked on the Hub, or when its SharePoint folder is closed to the partner
  Visitors group (`GPX TDD Scalable Demo Catalog Visitors`, `backend/config.py:211`;
  `backend/integrations/graph/partner_access.py`).
- **GXC videos** (library "GXC Video"): invisible to anyone without Access GXC videos; downloads
  follow an Admin switch (`docs/HANDOVER-DEPLOYMENT.md` §5). The smoke test expects the switch
  **on** (`scripts/smoke_test.py`, `EXPECTED_SETTINGS`, "Liwei, 2026-11-08"). The SharePoint GXC
  group is kept by hand alongside the Hub group.
- **Archived**: moved into the library's `_Archive` folder, hidden from the Hub; restore from
  Content review (`docs/archive-test-2026-10-30.md`).
- **Create DemoBoard / sharing through Consensus**: only people on the Consensus licence list
  (`docs/HANDOVER-DEPLOYMENT.md` §5).

---

## 5. Data sources

| Source | How | Read / write | Code |
|---|---|---|---|
| **SharePoint** site EXT-TDD: libraries Demo Catalog, Demo Video, GXC Video; folder "TMH Training Video"; lists Hub Tasks and Demo Requests | Microsoft Graph, app-only, Sites.Selected | Reads by sync. Writes: Create New Demo, Edit metadata, archive/restore (move to `_Archive`), Brightcove migration, Hub Tasks, Demo Requests | `backend/integrations/graph/`; settings `backend/config.py:57-81, 217` |
| **Consensus** (`app.goconsensus.com`) | V1 API key (4 settings) for demos; V2 for tags (product, segment, funnel stage, industry), via OAuth or a hand-pasted `CONSENSUS_V2_TOKEN` that expires without warning | Read; DemoBoard and sharing for licensed people | `backend/integrations/consensus*.py`; `docs/HANDOVER-DEPLOYMENT.md` §3 |
| **Brightcove** | CMS API | **Read only**, for the Gallery migration; the credential could write, so the client has no write method | `backend/integrations/brightcove.py` |

- What becomes a catalogue entry: a top-level folder in Demo Catalog carrying a Demo Type, or
  with content type "CAD Model"; everything beneath is a file of it
  (`backend/integrations/graph/sync.py`, docstring). Demo Video and GXC Video each have their
  own mirror file (`backend/integrations/graph/video_sync.py`).
- Consensus demos are catalogue entries of their own, not joined to SharePoint kits
  (`backend/integrations/consensus_sync.py`, docstring). Hub-side overrides for a Consensus
  demo's product, segment etc. live in `owned/consensus_overrides.json` (commit `3c6bcb4`,
  2026-11-18).
- Products PTC no longer sells are filtered out in one place (`docs/HANDOVER-DEVELOPMENT.md`
  §1.4; `DIVESTED_PRODUCTS`, `backend/services/taxonomy.py:348`).
- Staging and production read and write **the same SharePoint**; only the Hub's own data is per
  slot. A migration or Create New Demo on staging makes real content
  (`docs/migration-sheets-2026-11-12.md`; *(session notes, 2026-11-26)*).
- Value Index (`backend/integrations/graph/value_index_sync.py`, `backend/services/value_index.py`):
  an AI-indexing experiment, paused until Seb replies *(session notes, 2026-11-25)*.

---

## 6. Daily operations

**Sync.**
- Automatic: twice a day at two hours chosen on Admin → Overview (defaults 06:00 and 18:00
  UTC), behind one on/off switch (`backend/auto_sync.py:55-61`). The hours are per slot; on
  2026-11-05 production ran at 00:00 and 06:00 UTC, staging at 18:00 and 06:00
  (`docs/stress-test-2026-11-06.md`).
- Manual: the Sync buttons on Admin, which need Run sync & migration. One run at a time via a
  lock file on the share; the lock is refreshed every minute and taken over after 10 minutes
  if its owner died (`backend/auto_sync.py:64-68`, 2026-11-26).
- Results and failed attempts are in each source's Sync history. A change of
  `sync.MAPPING_VERSION` forces a full rebuild on the next sync (`docs/HANDOVER-DEPLOYMENT.md` §4).

**Admin page** (`/admin`, View Admin) — tabs: Overview (sync, auto-sync, configuration),
Home page, GXC videos, Report owners, Search terms, Hub usage, Users & groups, Sign-ins
(`static/admin.html:86-97`). Every Admin change goes to the append-only Admin log
(`backend/admin_log.py`).

**Content health** (`/content-health`, Maintain content) — tabs: Health check, Content review,
Content access, Searches (`static/content-health.html:126-129`). Fix products (bulk product and
segment suggestions, 2026-11-25) is served by `/api/content-health/products`
(`backend/services/product_fix.py`).

**Migration page** (`/migration`, Run sync & migration) — upload a migration sheet, preview,
run. Runs execute inside the server, only where `MIGRATION_RUNNER_ENABLED` is set (staging)
(`backend/services/migration_jobs.py`, docstring). Which sheets were run, and their overlaps:
`docs/migration-sheets-2026-11-12.md`.

**Creating content in the Hub.** Create New Demo writes a kit or video folder into SharePoint;
"Multi-video upload" creates several videos from one sheet (Destination → Videos → Details →
Check & create) *(session notes, 2026-11-27)*. `UPLOAD_LIBRARY_OVERRIDES` must be empty outside
trials (`docs/HANDOVER-DEPLOYMENT.md` §3).

**Backup.** The production share has daily snapshots (33, latest 2026-11-21) and 14-day soft
delete (`docs/database-migration-plan-2026-11-22.md`, v3). Before a swap, download `owned/`
by hand as well (`docs/SWAP-CHECKLIST.md`). See §10 item 2.

---

## 7. Tests and the smoke test

- Unit and API tests: `python -m pytest tests/ -q` (`README.md`; same command in CI). Tests run
  against a temporary `DATA_DIR` (autouse fixtures in `tests/conftest.py`), so they never touch
  `data/runtime`. Last run: **1347 passed, 1 skipped** on 2026-11-28 (local, Python 3.12, at
  `6f40219` plus this pass's doc and docstring edits).
- Smoke test: `scripts/smoke_test.py`, read-only (no sync, no saving, no plays). It needs an API
  token with View the Hub on each slot, both in the environment variable `TMH_SMOKE_TOKENS`,
  comma-separated, never on the command line (`scripts/smoke_test.py`, docstring):

  ```
  python scripts/smoke_test.py --base https://dev-tmh.ptcxc.com --expect-version v2026.3.<run>
  ```

  Default target is production. Run it after every push to staging, from a PTC machine, because
  CI cannot reach staging (§3). Known warning: the PTC Ignition thumbnail returns 404, on
  production too *(session notes, 2026-11-28)*.
- Graph and Consensus connectivity checks: `scripts/check_graph.py`, `scripts/check_consensus.py`
  (read-only, `README.md`).

---

## 8. Open items and who to ask (2026-11-28)

Waiting on others — nothing to change before the named person confirms
*(session notes, 2026-11-26, "To Do list")*:

| Item | Ask |
|---|---|
| Product families: FlexPLM, Arena, Onshape as families of their own; navigation entries for them | Seb |
| Divested list: Integrity (renamed PTC RV&S, not divested) and Vuforia's reason | Seb and Elio |
| HubProducts choices cleanup (typos, duplicates, renames) | Elio first |
| Search API: who calls it, which fields; Growth OS token not yet issued (`docs/email-search-api-2026-11-19.md`) | Elio, Spatial and Search teams |
| Search-term groups review (`docs/search-terms-review-2026-11-24.md`) | Elio, Neal Spellman |
| A9: PTC Only visible to partners; Related/playlists without tag (`docs/A9-permission-test-demos-2026-11-18.md`) | Elio, Seb |
| Database plan (`docs/database-migration-plan-2026-11-22.md`): not urgent | Seb |
| Value Index: paused | Seb |
| Consensus migration to SharePoint: not started (`docs/consensus-migration-notes.md`) | Seb, Elio |
| Download Kit as one zip: not built (`docs/download-kit-zip-notes.md`) | Seb, Elio |
| Seb's 34 AI Portfolio clips: the sheet needs Narrated audio / Product version columns | Liwei, Seb |

Liwei's own decisions or tasks:
- When to swap staging (v230) to production (v211).
- How CI should verify a deploy, since the runners get 403 (not decided). Node 20 deprecation
  warnings on `actions/*@v4` *(session notes, 2026-11-26)*.
- The 3 V29 videos never migrated: parked *(session notes, 2026-11-24)*.
- Request notifications through Power Automate *(session notes, 2026-11-08)*.
- UI follow-ups: a small-fixes session (WS-M) is running; phone header and phone details order
  wait for Liwei *(session notes, 2026-11-28)*.

Known risks, unresolved:
- Consensus demos with duplicate titles get `-2`, `-3` ids in the order Consensus returns them,
  so a shared link could move after a reorder (`docs/HANDOVER-DEPLOYMENT.md` §4, measured
  2026-09-03).
- Partner access has not been tested with a real partner or a non-GXC second account
  (`docs/iot-ar-migration-2026-11-04/staging-check.md`; *(session notes, 2026-11-24)*). Seb
  said on 2026-11-02 that partners cannot reach the Hub today because of SSO and firewall rules;
  unverified *(session notes, access control)*.

---

## 9. Where to read next

| To … | Read |
|---|---|
| Change code | `docs/HANDOVER-DEVELOPMENT.md` (rules §1, "Changes since 2026-10-15"), then the module docstrings |
| Understand why a decision was made | `docs/ARCHITECTURE.md` |
| Deploy, swap, roll back | `docs/HANDOVER-DEPLOYMENT.md`, `docs/SWAP-CHECKLIST.md` |
| See what is planned | `docs/optimization-plan-2026-11-26.md`, `docs/BACKLOG.md` |
| Integrate with the search API | `docs/search-api.md` |
| Find any other doc | [INDEX.md](INDEX.md) |

---

## 10. Where the sources disagreed (found and fixed 2026-11-28)

Found while writing this handbook; fixed the same day at Liwei's request by changing the
documents (and two code comments) to match the code. No behaviour was changed.

1. **Dependencies pinned?** `docs/HANDOVER-DEPLOYMENT.md` §2 said `requirements.txt` was not
   pinned (D14); it is pinned since 2026-11-05. — fixed 2026-11-28 in `docs/HANDOVER-DEPLOYMENT.md`.
2. **Backup.** `docs/HANDOVER-DEPLOYMENT.md` §4 said recurring backup (D1) was unverified;
   `docs/database-migration-plan-2026-11-22.md` v3 found 33 snapshots on `portaldata`, latest
   2026-11-21. — fixed 2026-11-28 in `docs/HANDOVER-DEPLOYMENT.md` (staging's share is still
   marked "verify in portal": nobody has checked it).
3. **Stale sync lock.** Three hours in `docs/HANDOVER-DEPLOYMENT.md` §4 and in the
   `backend/auto_sync.py` module docstring; 10 minutes in code (`STALE_LOCK_SECONDS`). — fixed
   2026-11-28 in `docs/HANDOVER-DEPLOYMENT.md` and the `backend/auto_sync.py` docstring
   (comment text only).
4. **Deploy pipeline.** `docs/HANDOVER-DEPLOYMENT.md` §2 listed four steps; the workflow has a
   `verify` job. — fixed 2026-11-28 in `docs/HANDOVER-DEPLOYMENT.md` (step 5).
5. **`AUTH_MODE` swap trap.** `docs/HANDOVER-DEPLOYMENT.md` §3 said a slot without `AUTH_MODE`
   lets everyone in; since 2026-11-26 the app refuses to start on App Service. — fixed 2026-11-28
   in `docs/HANDOVER-DEPLOYMENT.md`.
6. **Worker count.** `docs/database-migration-plan-2026-11-22.md` said `ARCHITECTURE.md` claims
   `-w 4` and listed the plan tier as unknown in §1.2. — fixed 2026-11-28 in
   `docs/database-migration-plan-2026-11-22.md` §1.2 (P1v3; ARCHITECTURE records 1 worker). The
   v3 header table, which also mentions `-w 4`, was left as written: that page was sent to Seb,
   and only §1.2 was to change.
7. **SQL backend.** Described as present in `docs/database-migration-plan-2026-11-22.md` §1.2,
   the `backend/config.py` module docstring and `README.md` "Layout"; removed in `b4bd1ee`.
   — fixed 2026-11-28 in all three (the config.py change is comment text only).
8. **Syncing.** `README.md` "Keeping the index fresh" said nothing syncs automatically. — fixed
   2026-11-28 in `README.md`; its status table now points to this handbook.
9. **`index.html` ownership and `hub-ui.js`.** `docs/HANDOVER-DEVELOPMENT.md` §0, §4 and §5.1
   still called `index.html` Elio's 2.5 MB file under a non-invasive contract, and said it loads
   `static/js/hub-ui.js` (removed 2026-11-28). — fixed 2026-11-28 in
   `docs/HANDOVER-DEVELOPMENT.md` (Hub's own file since 2026-10-14, about 80 KB; §5.1 kept as
   history).
10. **Partners and "Request new asset".** `PARTNER_ALLOWED` includes it, but the inquiry endpoint
    refuses partners (`backend/routers/requests.py:60`). — fixed 2026-11-28 in
    `docs/HANDOVER-DEPLOYMENT.md` §5 and `docs/production-permissions-after-swap.md`.
11. **Number of permissions.** The October permission table showed 12; the code has 14.
    — fixed 2026-11-28 in `docs/production-permissions-after-swap.md` (note listing Request new
    asset and Preview the Value Roadmap) and `docs/HANDOVER-DEPLOYMENT.md` §5 (table row).
    Not changed: `archive/meeting-2026-10-30-update.md`, a sent message kept as history.
12. **GXC downloads.** Off in the code's default; Liwei set it on (2026-11-08), as the smoke test
    expects. — fixed 2026-11-28 in `docs/HANDOVER-DEPLOYMENT.md` §5.
13. **Companion list.** `docs/HANDOVER-DEVELOPMENT.md` called its companions "all current as of
    2026-09-08" and `ARCHITECTURE.md` "922 lines". — fixed 2026-11-28 in
    `docs/HANDOVER-DEVELOPMENT.md` (list rewritten, line count dropped).
14. **Partners signing in.** Not a document error but an untested assumption: the 2026-10-05
    design said partners' guest accounts can sign in; Seb said on 2026-11-02 they cannot.
    — noted 2026-11-28 in `docs/HANDOVER-DEPLOYMENT.md` §5 as "not tested with a real partner
    account". Settle it with a real partner account.

Seen in passing and **not** changed (outside the requested files): `README.md` "Search" still
mentions colours "in `/debug`", which no longer exists; `tests/test_repository.py` docstring
still says every test runs against both storage backends; `docs/HANDOVER-DEVELOPMENT.md`'s
module tables are the 2026-10-15 split (now flagged as such there).
