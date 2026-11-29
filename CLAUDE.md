# CLAUDE.md — Technical Marketing Hub (TMH)

Working notes for Claude sessions in this repo. Keep it short; details live in `docs/` and in the
project memory (`C:\Users\liwchen\.claude\projects\C--Work-TDD-Hub-technical-marketing-hub\memory\MEMORY.md`,
start with the newest `project_status_*` note).

## Talking to Liwei
- Chat replies, mid-turn progress lines and summaries: **Chinese**, concise.
- Thinking, code, comments, commit messages, generated docs and files: **English**.
- Before a batch of work, list the open questions and wait for answers; don't code on defaults.

## Hard rules
- **Never write to SharePoint, Graph, Consensus or Brightcove while testing.** Mock transports only.
  Read-only probes are fine (e.g. a PATCH with a wrong `If-Match` → 412 proves write access without writing).
- **mirror/owned split.** `DATA_DIR/mirror/` is a rebuildable cache that sync replaces wholesale;
  `DATA_DIR/owned/` is portal-authored and irreplaceable (`identity.json` keeps shared links alive).
  Touch `owned/` only through its owner module; `replace_source_rows()` is the only mirror writer.
- **Never point local tests or previews at the real `data/runtime` for writes** — use a copy in the scratchpad.
- **Commit locally, never push unasked.** Pushing `main` deploys to staging. Liwei reviews on the local
  server and says when to push; production swaps are always Liwei's.
- After an approved push: poll `https://dev-tmh.ptcxc.com/api/version` until it changes, then run
  `python scripts/smoke_test.py --base https://dev-tmh.ptcxc.com --expect-version <v>` (tokens in the
  `TMH_SMOKE_TOKENS` user env var — never print it). CI cannot reach staging (403).
- Never invent or infer numbers. Measure, date them, and say what was not checked.
- Don't switch branches inside a worktree folder; other sessions share them.
- Before proposing a feature from an old note, check `git log --all -i --grep=<topic>` and the code —
  several "open" ideas were already built or reversed.

## Layout
- `app.py` — FastAPI entry; `backend/routers/` REST, `backend/services/` logic,
  `backend/repositories/json_repo.py` file-backed catalogue, `backend/integrations/` Graph/Consensus/Brightcove clients.
- `static/js/hub/` — Hub front-end modules (`nav.js`, `filters.js`, `detail.js`, `cards.js`…),
  `static/js/shared/` shared helpers, `static/css/` (`base.css` shared visual basics). `index.html` is ours.
- Admin, Content health and Migration pages: `static/admin.html`, `static/content-health.html`, `static/migration.html`.
- Storage is JSON files only (SQL backend removed 2026-11-28). PostgreSQL plan: `docs/database-migration-plan-2026-11-22.md`.
- Platform optimization plan and its progress: `docs/optimization-plan-2026-11-26.md`.

## Run and test
- Dev server: preview config `hub` in `.claude/launch.json` (uvicorn, port 8001). `.claude/launch.json` is
  `skip-worktree` — never commit it.
- Tests: `python -m pytest tests/ -q` (~1,320 tests; each test gets its own temp `DATA_DIR`).
  Full suite green before handing work back.
- Environments: local → staging slot (`dev-tmh.ptcxc.com`, deployed by pushing `main`) → production
  (`tmh.ptcxc.com`, slot swap by Liwei). Auth is OIDC on both.
