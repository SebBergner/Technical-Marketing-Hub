import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.sessions import SessionMiddleware

import backend.logging_setup  # noqa: F401 -- configures logging on import
from backend.config import settings
from backend.version import app_version
from backend import admin_log, api_docs, csrf, oidc, static_delivery, view_as
from backend.repositories import json_repo
from backend.routers import (
    admin, assets, auth, collections, consensus, consensus_links, content_health, coverage,
    curation,
    disclaimer, graph, me,
    migration,
    reports, requests, search_api, search_terms, segments, status, support, taxonomy, uploads, vms,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Seed an empty catalogue ONLY when there is no way to fetch a real one.

    The seed is a 452-asset snapshot of an xlsx export, so a fresh clone with
    no credentials still runs and shows something. Once credentials exist it is
    the wrong answer, and it used to be loaded whenever the catalogue happened
    to be empty -- which meant deleting data/runtime silently resurrected stale
    data, and left both the seed and the live sync present at once. That cost
    two real bugs: 907 rows for 455 assets, then 288 assets retired by mistake.

    So it is now conditional on the sources being unreachable rather than on
    the catalogue being empty. Configured credentials means sync is the answer,
    and an empty catalogue that says so is more honest than a stale full one.
    """
    from backend.auth import log_security_warnings
    from backend.deps import build_repo

    log_security_warnings()
    # Partners are anonymous in the activity records (2026-10-09); this drops
    # identity written before that, and does nothing once the files are clean.
    from backend import activity
    try:
        activity.scrub_partners()
    except Exception:                                      # noqa: BLE001
        logging.getLogger(__name__).exception("could not scrub partner identity")
    from backend.repositories.base import AssetQuery
    from backend.seed import load_seed

    repo = build_repo()
    empty = repo.list(AssetQuery(limit=1)).total == 0
    can_fetch = settings.graph_configured or settings.consensus_configured

    if empty and can_fetch:
        print("[startup] catalogue is empty and credentials are set — "
              "POST /api/graph/sync and /api/consensus/sync to populate it "
              "(buttons on /admin)")
    elif empty and os.path.exists(settings.seed_path):
        result = load_seed(repo)
        print(f"[startup] no source credentials — seeded {result['assets']} assets "
              f"from the xlsx snapshot. This data is STALE; it exists so a fresh "
              f"clone runs. Configure GRAPH_* / CONSENSUS_* and sync for real data.")

    # Create New Demo reads each library's options from SharePoint; the
    # Demo Catalog's take ~13 s cold. Read them now, in the background, so
    # the first person to open the form does not wait (2026-10-15).
    if settings.graph_configured:
        import threading

        def warm():
            try:
                from backend.integrations.graph.client import get_graph_client
                from backend.integrations.graph import upload_writer
                from backend.services import upload_targets
                client = get_graph_client()
                for key in upload_targets.TARGETS:
                    upload_writer.resolve(client, upload_targets.target(key))
            except Exception:                              # noqa: BLE001
                logging.getLogger(__name__).info("upload options not warmed", exc_info=True)
        threading.Thread(target=warm, daemon=True, name="hub-warm-upload-form").start()

    # The daily sync's loop. It only syncs when switched on from the Admin
    # page -- see backend/auto_sync.py.
    task = None
    if settings.auto_sync_scheduler:
        import asyncio
        from backend import auto_sync
        task = asyncio.create_task(auto_sync.scheduler())
        # Content health -> Searches, worked out at 04:00 Boston time
        # (services/search_insights_store.py).
        from backend.services import search_insights_store
        insights_task = asyncio.create_task(search_insights_store.scheduler())
        # Dashboard -> Coverage, counted once a month (services/coverage.py).
        from backend.services import coverage as coverage_service
        coverage_task = asyncio.create_task(coverage_service.scheduler())
    # A migration run started from /migration and interrupted by a restart
    # carries on from its batch log (backend/services/migration_jobs.py).
    # Only where runs are enabled; it returns at once and runs in a thread.
    if settings.migration_runner_enabled:
        from backend.services import migration_jobs
        migration_jobs.auto_resume()
    # Create New Demo's options, read ahead so the first person to open it
    # after a restart (a swap) does not wait for them (2026-10-27).
    if settings.auto_sync_scheduler:
        from backend.integrations.graph import upload_writer
        upload_writer.warm_soon()
    yield
    if task:
        task.cancel()
        insights_task.cancel()
        coverage_task.cancel()


app = FastAPI(
    title="TDD Portal",
    description="Unified catalogue for PTC Technical Demo Development content.",
    version="0.2.0",
    lifespan=lifespan,
    # FastAPI's own /docs, /redoc and /openapi.json are open to anyone who
    # gets in; backend/api_docs.py serves them to View Admin only (D4).
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

app.include_router(auth.router)
app.include_router(assets.router)
app.include_router(search_api.router)
app.include_router(taxonomy.router)
app.include_router(reports.router)
app.include_router(coverage.router)
app.include_router(segments.router)
app.include_router(requests.router)
app.include_router(uploads.router)
app.include_router(consensus.router)
app.include_router(curation.router)
app.include_router(graph.router)
app.include_router(admin.router)
app.include_router(migration.router)
app.include_router(oidc.router)
app.include_router(vms.router)
app.include_router(support.router)
app.include_router(support.admin_router)
app.include_router(search_terms.router)
app.include_router(disclaimer.router)
app.include_router(disclaimer.welcome_router)
app.include_router(status.router)
app.include_router(content_health.router)
app.include_router(me.router)
app.include_router(collections.router)
app.include_router(consensus_links.router)
app.include_router(api_docs.router)

# Middleware, innermost first. Starlette wraps each new one around the ones
# already added, so the order below is the reverse of the order a request
# meets them in: canonical_host, then the session, then the sign-in gate.
# The gate must sit inside SessionMiddleware because it reads the session;
# the host redirect sits outside everything, so a request on the wrong host
# never touches a cookie at all.
#
# All three are installed in every AUTH_MODE and decide per request whether
# to act, so switching mode is a setting and a restart, never a code change.
# Outside oidc mode the session is never written, so no cookie is ever set.
# The Admin log is innermost: by the time an answer passes it, the route is
# known and require_perm() has said who acted (backend/admin_log.py).
# Compression is innermost of all (WS-C, 2026-11-26: the Hub's scripts and
# /api/assets went out uncompressed). Here it sees each answer whole; the
# @app.middleware("http") layers outside re-send bodies in pieces, which
# would hide the size from minimum_size and gzip even a 15-byte /health.
# Pictures, video, 206 range answers and downloads are left alone
# (static_delivery.GZIP_EXCLUDE).
# Innermost: the catalogue's files are looked at once per request
# (json_repo.CatalogueOncePerRequest, WS-E 2026-11-28).
app.add_middleware(json_repo.CatalogueOncePerRequest)
app.add_middleware(GZipMiddleware, minimum_size=1024,
                   exclude_content_types=static_delivery.GZIP_EXCLUDE)
app.add_middleware(admin_log.middleware)
# A preview ("View the Hub as a group", A9) is read-only: inside the session,
# outside the Admin log, so a refused attempt is neither run nor logged.
app.add_middleware(view_as.ReadOnly)
app.middleware("http")(oidc.require_sign_in)
app.add_middleware(
    SessionMiddleware,
    secret_key=oidc.session_secret(),
    session_cookie=oidc.SESSION_COOKIE,
    max_age=settings.session_timeout_hours * 3600,
    # lax, not strict: the return from Microsoft is a top-level navigation
    # from another site, and strict would withhold the very cookie that
    # holds the sign-in being completed.
    same_site="lax",
    https_only=settings.https_only,
)
app.middleware("http")(oidc.canonical_host)
# Writes only from the Hub's own pages (backend/csrf.py): outside everything
# but the security headers, so a forged write never reaches a cookie or a
# route, and its 403 still carries the headers.
app.middleware("http")(csrf.check_origin)


CONTENT_SECURITY_POLICY = ("frame-ancestors 'self'; script-src 'self'; "
                           "object-src 'none'; base-uri 'self'")


@app.middleware("http")
async def security_headers(request, call_next):
    """On every answer, redirects and errors included (D3, 2026-10-30).

    Framing is limited to the Hub itself: nothing embeds it, and sign-in could
    not work in another site's frame anyway. No fuller Content-Security-Policy:
    the pages frame SharePoint and Consensus and use inline styles, and one
    wrong source would break previews for everybody. HSTS only where the slot
    is HTTPS, so a local run on http is untouched.

    Scripts, plugins and <base> are locked to the Hub (2026-11-26): none of
    the pages has an inline script, an on*= attribute or an eval, so
    `script-src 'self'` costs nothing and turns an injected <script> into
    a dead one. frame-src, style-src and img-src stay open for the reason
    above. The API reference sends its own policy (backend/api_docs.py)."""
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if settings.https_only:
        response.headers.setdefault("Strict-Transport-Security", "max-age=15552000")
    return response


@app.get("/admin", include_in_schema=False)
async def admin_page(request: Request):
    """The Admin page. Its own file because it is ours, index.html is
    Elio's, and the two must not collide.

    Served to anyone — the page itself decides what to show, and every figure
    on it comes from /api/admin/overview, which does not."""
    return static_delivery.page_response(request, os.path.join(BASE_DIR, "static", "admin.html"))


@app.get("/content-health", include_in_schema=False)
async def content_health_page(request: Request):
    """Content health (2026-11-11): the content tools, for Maintain content.
    Served like /admin; every figure comes from /api/content-health/..., which
    checks the permission."""
    return static_delivery.page_response(request, os.path.join(BASE_DIR, "static",
                                                               "content-health.html"))


@app.get("/reports", include_in_schema=False)
async def reports_page():
    """Hub activity now lives inside the Hub (#/activity, 2026-10-14: in the
    main page's design, not the Admin page's); this keeps old links working."""
    return RedirectResponse("/#/activity", status_code=302)


@app.get("/demo/upload/{upload_id}", include_in_schema=False)
async def demo_of_upload(upload_id: str):
    """The permanent Hub link the upload API hands out (Seb, 2026-10-16): the
    demo's page once the Hub has read the new folder, until then My demos,
    which says where it stands. Behind sign-in like every page."""
    from urllib.parse import quote
    from backend.deps import build_repo
    from backend.services import uploads
    # Only to find where to send them; the demo's page decides what they see.
    repo = build_repo()
    try:
        record = uploads.get(repo, upload_id)
    except LookupError:
        return RedirectResponse("/", status_code=302)
    ids = repo.ids_by_folder() if hasattr(repo, "ids_by_folder") else {}
    asset_id = ids.get(record.get("folder_id"))
    return RedirectResponse(f"/#/asset/{quote(asset_id, safe='')}" if asset_id else "/#/upload",
                            status_code=302)


@app.get("/migration", include_in_schema=False)
async def migration_page(request: Request):
    """Content migrations into SharePoint, one section per source
    (Brightcove Gallery first). Its own page, like /admin, and not linked
    from index.html or /admin (Liwei, 2026-09-28).

    Served to anyone for the same reason as /admin: the page decides what to
    show, and every figure on it comes from /api/migration/..., which is
    behind the admin sign-in.

    `no-cache` (backend/static_delivery.py): without it the browser kept
    serving a superseded copy of this page after it changed (seen 2026-09-28,
    a new element missing from the DOM while the server was already
    returning it)."""
    return static_delivery.page_response(request, os.path.join(BASE_DIR, "static", "migration.html"))


# /debug, the plain data inspector, was removed 2026-09-28 for security at
# Liwei's request: it was served to anyone, with buttons for sync and
# SharePoint write-back. Its duties live on /admin, behind the admin sign-in.
# /api/debug/backend, its read-only diagnostics, was removed 2026-11-29 (D7):
# its storage report lost its purpose with the SQL layer (removed in b4bd1ee),
# and everything else it said is on the Admin overview (environment,
# integrations, auth warnings).
#
# Static files: `/static/v<build>/...` is immutable for a year, plain
# `/static/...` is revalidated every time (it used to be RevalidatingStatic:
# a stale hub-api.js once kept running after a change). Why, and what a local
# checkout gets: backend/static_delivery.py.
app.mount("/static", static_delivery.VersionedStatic(directory=os.path.join(BASE_DIR, "static")),
          name="static")


@app.get("/health")
def health():
    """503 when the data is not there (backend/health.py). A plain def, so
    the look at the share runs in the thread pool, not on the event loop."""
    from fastapi.responses import JSONResponse
    from backend import health as checks
    ok, body = checks.check()
    return JSONResponse(body, status_code=200 if ok else 503,
                        headers={"Cache-Control": "no-store"})


@app.get("/api/version")
async def version():
    """What the sidebar prints, bottom-left beside the PTC mark.

    Public, and deliberately so: it is the first thing to ask for when
    somebody reports a problem, and requiring a sign-in to find out which
    build you are on would defeat the reason it is on screen at all.
    """
    return {"version": app_version()}


@app.get("/")
async def index(request: Request):
    """The Hub's page, fed from the live API by static/js/hub/ (main.js).

    It began as Elio's concept mock-up; since 2026-10-14 it is ours (Liwei:
    "only a concept reference"), and the mock content has been removed.
    """
    # no-cache: revalidate every time, so a deploy never leaves a browser on
    # an old page that names scripts or styles which have since changed.
    return static_delivery.page_response(request, os.path.join(BASE_DIR, "index.html"))
