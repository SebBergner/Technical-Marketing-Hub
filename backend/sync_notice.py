"""The sync-failure notice at the top of the Hub and Admin pages (D4, Liwei
2026-11-29: "顶部提示").

A failed sync was recorded (Admin -> Overview, "Last attempt", and the source's
Sync history) but nobody saw it unless they went looking. This says, to the
people who can act on it, which source failed, when, and the short error.

What counts:

* The **latest attempt** of each source: SharePoint (the catalogue sync, which
  also reads Demo Video, GXC Video, the Demo Catalog pages, VM pages and
  partner access) and Consensus. A later successful run of that source clears
  it by itself; an older failure followed by a success is history, not news.
  Manual and daily (auto) syncs are recorded the same way, so they count the
  same.
* A SharePoint run that succeeded while one of the libraries read with it
  failed alone (`last_result.<part>.ok is False`): that part is named. Those
  failures were only in the run's summary, so they were the quietest of all.

Who sees it: View Admin or Maintain content (backend/access.py), never a
partner and never an API token. Everyone else gets no `sync_alerts` key at all.

Read from `sync_state` (the owned file record_sync_attempt writes on every
attempt, next to its line in sync_runs.jsonl): one small JSON document whatever
the length of the history, and the same facts Admin's "Last attempt" shows, so
the notice and the page never disagree. The Hub asks on every load, through
/api/auth/me, which it already calls.
"""
from __future__ import annotations

import logging

from backend.access import Perm

log = logging.getLogger(__name__)

#: The sources a sync attempt is recorded for, as the pages name them.
SOURCES = {"sharepoint": "SharePoint", "consensus": "Consensus"}

#: The parts a SharePoint run reads besides the catalogue, each failing alone
#: (backend/routers/graph.py _run_sync).
PARTS = {"demo_video": "Demo Video", "gxc_video": "GXC Video", "demo_pages": "Demo Catalog pages",
         "vm_pages": "VM pages", "partner_access": "Partner access"}

#: The error is already cut to 300 characters when stored; the notice is one
#: line, and the full text is on Admin.
ERROR_CHARS = 160


def may_see(user) -> bool:
    """View Admin or Maintain content; never a partner, never a token."""
    if getattr(user, "token_name", None) or getattr(user, "is_partner", False):
        return False
    return user.can(Perm.VIEW_ADMIN) or user.can(Perm.MAINTAIN)


def _short(text) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= ERROR_CHARS else text[:ERROR_CHARS - 1].rstrip() + "…"


def current(repo) -> list[dict]:
    """One entry per source (or SharePoint part) whose latest attempt failed.

    Never raises: a notice that cannot be worked out must not take the
    caller's page down with it."""
    reader = getattr(repo, "sync_state", None)
    if reader is None:
        return []
    out: list[dict] = []
    try:
        for source, label in SOURCES.items():
            state = reader(source) or {}
            at = state.get("last_attempt_at")
            if not at:
                continue
            if state.get("last_attempt_ok") is False:
                out.append({"source": source, "label": label, "at": at,
                            "error": _short(state.get("last_error")) or "No error text recorded."})
                continue
            result = state.get("last_result") or {}
            for part, part_label in PARTS.items():
                outcome = result.get(part) if isinstance(result, dict) else None
                if isinstance(outcome, dict) and outcome.get("ok") is False:
                    out.append({"source": f"{source}/{part}", "label": f"{label} · {part_label}",
                                "at": at, "error": _short(outcome.get("error"))
                                or "No error text recorded."})
    except Exception:                                        # noqa: BLE001
        log.warning("could not work out the sync notice", exc_info=True)
        return []
    return out
