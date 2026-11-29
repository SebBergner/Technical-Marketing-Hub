# TDD Portal (Technical Marketing Hub)

One searchable home for all PTC Technical Demo Development content — Videos, LDKs, VDKs and
Virtual Machines — replacing today's split across SharePoint, Brightcove, Consensus and
Seismic / PTC Velocity.

The Portal is an **index and dispatcher**: it never stores content. SharePoint stays the system
of record; Consensus and PTC Velocity stay the external-share mechanisms.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full design.

## Run it

```bash
pip install -r requirements.txt
python -m uvicorn app:app --reload --port 8000
```

- The Hub — http://127.0.0.1:8000
- Admin — http://127.0.0.1:8000/admin (needs a real sign-in; see `docs/HUB-HANDBOOK.md` §3)
- Interactive API docs — http://127.0.0.1:8000/docs (View Admin only, `backend/api_docs.py`)

The `/debug` data inspector was removed on 2026-09-28 (`app.py`); its duties are on `/admin`.

No configuration needed. Storage defaults to JSON files under `data/runtime/`, seeded from
`data/seed/assets.json` on first run.

```bash
python -m pytest tests/ -q
```

## Layout

Checked against the tree on 2026-11-28. `docs/HUB-HANDBOOK.md` §2 explains how the parts fit.

```
app.py                     FastAPI entry point; serves /, /admin, /content-health, /migration
index.html                 the Hub page
backend/
  config.py                env-driven settings (see .env.example)
  models.py                Pydantic — the shape of data at the API edges
  deps.py                  FastAPI dependency wiring
  auth.py  oidc.py         sign-in (AUTH_MODE: oidc on Azure) and the current user
  access.py                permissions and groups (RBAC)
  csrf.py  file_safety.py  write protection; atomic writes and cross-process locks
  auto_sync.py             the twice-daily sync loop
  health.py  view_as.py    /health; "View the Hub as a group"
  integrations/graph/      SharePoint: client, sync (pull), writeback, uploads, migration writer
  integrations/            Consensus (V1, V2, OAuth, sync), Brightcove (read only)
  repositories/            AssetRepository interface (base.py) + JsonAssetRepository (json_repo.py)
  routers/                 REST endpoints
  services/                logic without HTTP (search terms, review, uploads, migration, usage, …)
data/seed/assets.json      452-asset snapshot, loaded only when no source is configured
static/
  js/hub/                  the Hub's ES modules, no build step
  js/shared/               helpers shared by all pages
  js/admin/  js/content-health/   the two tool pages
  css/                     base.css, hub.css, admin.css, migration.css
scripts/
  smoke_test.py            read-only check of a deployed slot (needs TMH_SMOKE_TOKENS)
  check_graph.py           read-only Graph access check — RUN THIS FIRST
                           --writeback also checks write readiness
  check_consensus.py       read-only Consensus connectivity check
  extract_seed.py, import_sharepoint.py, migrate_brightcove.py, …   one-off and helper scripts
tests/
```

### The one rule worth knowing before touching storage

Data is split into two groups and **they must never share a record**:

```
data/runtime/
  mirror/   rebuildable cache of SharePoint — sync replaces it wholesale
  owned/    Portal is the system of record — sync must NEVER touch it
```

Put a human-authored value in a mirror record and the next sync destroys it, silently, weeks later.
`replace_source_rows()` is the only sanctioned writer of mirror data, and
`tests/test_repository.py` guards the boundary. (It once ran against a JSON and an SQL backend;
only the JSON one exists since 2026-11-28.)

`owned/identity.json` is the most important file: it pins a stable slug to a source item, so a link
shared in March still resolves in December after the file has been renamed. Lose it and every link
ever shared breaks.

### Storage backend

Files only (`JsonAssetRepository`). An SQL-backed repository existed until 2026-11-28 and was removed
unused; the move to PostgreSQL is planned in `docs/database-migration-plan-2026-11-22.md`.

## Status

**For the state today read `docs/HUB-HANDBOOK.md` (2026-11-28), then
`docs/HANDOVER-DEPLOYMENT.md` and `docs/HANDOVER-DEVELOPMENT.md`.** The table
below is the early-project state (September 2026), left as a record and not
corrected in place: the front end is API-driven, sign-in is OIDC, both sources
sync automatically, and `/debug` no longer exists.

| | |
|---|---|
| Frontend | Mockup split into static files. **Not** API-driven yet — Elio is still iterating on `index.html`, so it is deliberately untouched. |
| Data inspector | `/debug` — plain page for viewing the data. Not the product UI. |
| API | Catalogue, facets, rails and Consensus over the seed data. |
| Storage | JSON files behind the repository interface. No Azure SQL. `DATA_DIR` must point at an Azure Files mount before real users submit anything — App Service local disk is ephemeral. |
| SharePoint / Graph | **Client, sync and write-back built and fully tested against mocks.** Waiting only on IT for credentials. |
| Metadata proposals | Consensus UUID suggestions with human review at `/api/curation/*`. |
| Write-back | Accepted proposals push to SharePoint columns. Dry run by default; never overwrites an existing value. |
| Consensus | Client, matching and reconciliation built. Running on the stub until credentials are set. |
| Auth | App Service Easy Auth (Entra ID), with viewer / curator roles. Off locally by default. |

**As of 2026-09-08, for real:** the frontend is fully API-driven and
deployed live; Graph and Consensus credentials have been set for weeks and
both sources sync (manually — no scheduler yet); Easy Auth is set at the
app-settings level but not enforced at the platform level, so reads are
public and writes need the curator role, which nobody currently holds. Full
detail in the two documents linked above.

### Keeping the index fresh

**The Hub syncs itself twice a day** (`backend/auto_sync.py`): at two hours
chosen on Admin → Overview (defaults 06:00 and 18:00 UTC), behind one on/off
switch, per slot. The switch starts off on a fresh data directory, and the
`AUTO_SYNC_SCHEDULER` setting turns the loop off entirely (tests, scripts).
A lock file on the data share lets only one process sync at a time; it is
refreshed every minute and taken over after 10 minutes if its owner died.

Searching never calls either API: it reads `mirror/*.json` in memory, so
Consensus being down cannot take the Hub with it. Each source's Sync history on
Admin shows when it last ran and every failed attempt.

To sync by hand: the Sync buttons on Admin → Overview (permission Run sync &
migration), or the same endpoints, `POST /api/graph/sync` (answers 202 and runs
in the background) and `POST /api/consensus/sync`.

Each replaces **only its own** source's mirror, wholesale; Hub-owned data is
never touched. A sync that would shrink a source below `SYNC_SHRINK_FLOOR`
(0.85) of what the mirror holds is refused and recorded as a failed attempt.

**The seed only loads when neither source is configured.** It is a 452-asset
xlsx snapshot that exists so a fresh clone runs without credentials. It used to
load whenever the catalogue was empty, which meant deleting `data/runtime`
silently resurrected stale data — and cost two real bugs when it coexisted with
a live sync. With credentials set you get an empty catalogue and a startup line
telling you to sync, which is more honest than a stale full one.

### Search

One index over every platform. `GET /api/assets` filters and ranks SharePoint
and Consensus content together; `source` says which a result came from, so the
UI can label it (blue / orange in `/debug`).

**Every word must appear, in any order.** `Creo overview` finds
`Creo Parametric Overview` — the filter used to test the whole query as one
substring, so that returned nothing. Adding a word narrows the results.

**Ranking is `relevance` by default**, which degrades to `recent` when there is
no search text, so browsing is unchanged. Six tiers — exact title, title
prefix, title word, title substring, all terms scattered in the title, all
terms anywhere — then *span* (how far into the title you must read before every
term has appeared) breaks ties, then recency. Span matters more than it sounds:
a multi-word query lands almost everything in two tiers, and it is what puts
`Codebeamer Overview VDK v.1` above `PTC NEXT - Spring 2026 - Codebeamer …`.

`backend/services/relevance.py` owns both membership and order, deliberately —
written separately they drift, and the failure is silent.

**Two filters reach across platforms.** `language` (both sides 100% covered)
and `family` — the product family. SharePoint records the specific module
(`Windchill PDMLink`), Consensus the brand (`Windchill`), and only 6 product
names appear verbatim in both, so filtering by `product` is effectively
SharePoint-only while `family` reaches everything.

### Wiring up Consensus

Built against the OpenAPI spec at
`https://app.goconsensus.com/api-documentation/openapi.yaml`. Three things about
that API are unusual enough to trip you up:

- **Auth is a body object, not a header.** Every call carries
  `auth: {api_key, api_secret, user_email, source_name}`. The spec declares no
  `securitySchemes` and every path is `security: []`.
- **Everything is POST**, including search.
- **Responses wrap twice**: `{"data": {"items": [...]}, "status": 200}`, and the
  `status` *inside the body* is authoritative — a 400 can arrive over HTTP 200.

Set the five `CONSENSUS_*` variables from `.env.example`, then run this first:

```bash
curl localhost:8000/api/consensus/probe
```

It calls `info/userInfo` (cheapest authenticated call) to verify credentials,
then one `demo/search`, and prints the live field names beside our mapping.

Two things the spec does not pin down, so both are handled as config rather than
assumptions: the `share_to` item shape (sent as `{email, first_name, last_name}`,
inferred from the documented *response*), and the viewer URL — sends return only
a hash, so the URL comes from `CONSENSUS_VIEWER_URL_TEMPLATE`.

**Sharing.** `POST /api/share/consensus` with `trackable: true` creates a
DemoBoard and **requires `organization`** — the customer the board is for.
`trackable: false` returns an untracked marketing link instead. Pass
`is_test: true` to exercise the whole path without polluting real reporting;
test sends deliberately do not increment share counts.

Engagement metrics are **not available** from `demo/search` or `demosDetails`.
`view_count` stays null rather than being faked; it would need `trackDemoBoards`.

### Turning on authentication

Identity arrives as **HTTP headers** that App Service Easy Auth injects. Headers
can be forged by anything able to reach the app without passing the auth gate,
so they are trusted **only** when `AUTH_MODE=easyauth` is set explicitly. The
default, `disabled`, ignores them outright — a forged header on a laptop grants
nothing.

The opposite mistake is the dangerous one: deploying and forgetting to set
`AUTH_MODE`, which would make every caller a curator. `GET /api/auth/me` and
the Admin overview (`GET /api/admin/overview`) both return a `warnings` list
that says so, and it is logged at startup. **Check that list after any deploy.**

In Azure, on the `Technical-Marketing-Hub` App Service:

1. **Authentication** → Add identity provider → Microsoft → your Entra ID tenant.
2. Set unauthenticated requests to **"Require authentication"** (HTTP 302). If
   this is left on "Allow anonymous", the header trust becomes a bypass.
3. Add app settings: `AUTH_MODE=easyauth` and `AUTH_CURATOR_GROUPS=<group id>`.
4. To emit group claims, add the **groups** optional claim to the app
   registration's token configuration — or define an app role named `curator`
   and assign it, which needs no group ids.
5. Confirm with `GET /api/auth/me`: `enforcing: true`, `warnings: []`.

**Roles.** `viewer` (any signed-in user) can read and share externally.
`curator` can additionally decide metadata proposals and trigger a sync — the
actions that will write to SharePoint. Being signed in does not make you a
curator; that fails closed on purpose.

### Wiring up SharePoint (Graph)

`Sites.Selected` is a **two-step** grant: admin consent for the permission, and
then a per-site grant via `POST /v1.0/sites/{siteId}/permissions`. Step 1 alone
grants nothing. When step 2 is missed you get a valid token and `403` on every
call — indistinguishable from a code bug unless you know.

So when IT delivers the credentials, run this before anything else:

```bash
python scripts/check_graph.py --columns
```

It separates "bad credentials" from "missing site grant", and `--columns` dumps
the **real internal column names**. Graph returns internal names
(`Demo_x0020_Type`), not display names, and they vary with how each column was
created — `backend/integrations/graph/sync.py` accepts several plausible
spellings until the real ones are confirmed.

Then `POST /api/graph/sync` replaces the mirror. Portal-owned data — stable
slugs, curation, the Value Roadmap index, counters — is never touched.

### Write-back: pushing accepted proposals into SharePoint

This is the **only** code that changes a system of record, so it is deliberately
awkward to do by accident.

```bash
python scripts/check_graph.py --writeback
```

That checks the two preconditions — the grant includes `write`, and the
`ConsensusUUID` column exists — without writing anything. Then:

| | |
|---|---|
| `GET /api/graph/writeback/backlog` | how much is queued. Needs no credentials |
| `POST /api/graph/writeback` | **dry run** — reports what would change |
| `POST /api/graph/writeback?dry_run=false` | actually writes |

`dry_run` defaults to true. The values being written come from a matcher that
produced five confident-looking false positives against the real catalogue
before it was tightened, so looking first is worth one extra call per item.

**It never overwrites an existing value.** Each item is re-read immediately
before writing, and there are three outcomes a blind PATCH would collapse into
one:

- column already holds the proposed value → nothing to do, leaves the backlog
- column is empty → written
- column holds something **different** → `conflict`, nothing written

That last case is the point. An accepted proposal reflects what was true when a
human reviewed it, possibly days ago, and SharePoint's own UI is a second
writer. The ETag closes the remaining gap, so even an edit landing between our
read and our write fails loudly instead of being lost.

Two failures abort the whole run rather than repeating 450 times: a **missing
column** and a **read-only grant**. Both fail identically for every item, so
one clear instruction beats fifty identical errors.

**Attribution.** App-only Graph writes appear in SharePoint as the application,
not the person — so SharePoint's version history cannot tell you who did this.
`owned/metadata_edits.jsonl` records both the curator who accepted the value and
the one who ran the job. It is the only place that survives.

Assets still carrying the spreadsheet importer's path instead of a Graph item id
report `not_synced`; run a sync first. Written values are **not** copied into the
mirror — SharePoint owns them, and they return through normal sync.
