"""The Customer Data Disclaimer everyone accepts before using the Hub.

Elio, 2026-11-05: PTC's customer data disclaimer as a pop-up with one
"Accept" button, shown once, then again every twelve months; and (Liwei's
question, Elio: "I love that idea") a record of who accepted, on Admin ->
Users & groups.

Recorded on the server against the signed-in account, not in a cookie: it
then follows the person to every browser and device, and the list is the
proof. One row per person (owned/disclaimer_acceptances.json), the latest
acceptance with how many times they have accepted.

Asked again when the last acceptance is ASK_AGAIN_DAYS old, or when the text
changes (VERSION): an acceptance is of the words it was shown.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone

from backend.config import settings

FILE = "disclaimer_acceptances.json"
ASK_AGAIN_DAYS = 365
#: Change it whenever TEXT changes: everyone is then asked again.
VERSION = "2026-12-14"

TITLE = "Customer Data Disclaimer"
#: Word for word from the revised text Liwei sent (2026-12-14), which replaced
#: the 2026-11-05 wording Elio sent (SharePoint's original pop-up).
INTRO = ("PTC is making customer datasets available to you subject to the terms below. "
         "By clicking \u201cAccept,\u201d you agree to these terms. If you are accepting on "
         "behalf of a company or other organization, you also represent and warrant that "
         "you have the authority to bind that organization to them.")
#: (heading, text) per numbered term; the pop-up shows the heading in bold.
TERM_PARTS = (
    ("Confidentiality and permitted use.",
     "The dataset and the information in it are the confidential information of PTC\u2019s "
     "customers. You may use the dataset solely to demonstrate PTC products, and for no "
     "other purpose. You may not disclose or provide the dataset to any third party."),
    ("Ownership and modifications.",
     "All intellectual property rights in the dataset belong to PTC\u2019s customers. You "
     "may not modify the dataset, create derivative works from it, or claim any rights in "
     "it, other than the transformations inherent in using the dataset within PTC products "
     "for demonstration purposes."),
    ("No warranty; limitation of liability.",
     "The dataset is provided \u201cas is,\u201d without warranties of any kind. To the maximum "
     "extent permitted by applicable law, neither PTC, its customers, nor their respective "
     "affiliates, directors, officers, or employees will be liable for any loss or damage "
     "arising from your use of the dataset."),
    ("Return or destruction.",
     "If PTC or a customer asks, you will promptly stop using the dataset and return or "
     "securely destroy all copies in your possession or control."),
)
#: Each term as one string (heading and text), as the API has always sent them.
TERMS = tuple(f"{head} {body}" for head, body in TERM_PARTS)


def _path(data_dir: str | None = None) -> str:
    return os.path.join(data_dir or settings.data_dir, "owned", FILE)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def key_of(user) -> str | None:
    """Whom an acceptance belongs to: the sign-in's email, else its account.
    None for a program using an API token, which accepts nothing."""
    if getattr(user, "token_name", None):
        return None
    for value in (getattr(user, "email", None), getattr(user, "username", None),
                  getattr(user, "object_id", None)):
        if value:
            return str(value).strip().lower()
    if getattr(user, "is_dev_principal", False):
        return "local-developer"
    return None


def load(data_dir: str | None = None) -> dict:
    try:
        with open(_path(data_dir), encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}
    return data if isinstance(data, dict) else {}


def due(row: dict | None, now: datetime | None = None) -> bool:
    """Whether this person must accept (again)."""
    if not row or row.get("version") != VERSION:
        return True
    try:
        at = datetime.fromisoformat(row["accepted_at"])
    except (KeyError, TypeError, ValueError):
        return True
    return (now or _now()) - at >= timedelta(days=ASK_AGAIN_DAYS)


def text() -> dict:
    return {"title": TITLE, "intro": INTRO, "terms": list(TERMS),
            "term_headings": [head for head, _ in TERM_PARTS], "version": VERSION,
            "ask_again_days": ASK_AGAIN_DAYS}


def status(user, data_dir: str | None = None) -> dict:
    """What the Hub needs on load: whether to show it, and the words."""
    key = key_of(user)
    row = load(data_dir).get(key) if key else None
    return {**text(), "required": bool(key) and due(row),
            "accepted_at": (row or {}).get("accepted_at")}


def accept(user, data_dir: str | None = None, now: datetime | None = None) -> dict:
    """Record that this person accepted the current text. Returns their row."""
    from backend.file_safety import locked, write_json
    key = key_of(user)
    if not key:
        raise ValueError("Only a signed-in person can accept the disclaimer.")
    path = _path(data_dir)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    at = (now or _now()).isoformat(timespec="seconds")
    with locked(path):
        data = load(data_dir)
        before = data.get(key) or {}
        row = {"key": key,
               "email": getattr(user, "email", None) or before.get("email"),
               "name": getattr(user, "name", None) or before.get("name"),
               "accepted_at": at, "version": VERSION,
               "first_accepted_at": before.get("first_accepted_at") or at,
               "times": int(before.get("times") or 0) + 1}
        data[key] = row
        write_json(path, data, ensure_ascii=False, indent=1)
    return row


def listing(data_dir: str | None = None, now: datetime | None = None) -> list[dict]:
    """Everyone who has accepted, newest first, with when it is due again."""
    now = now or _now()
    rows = []
    for row in load(data_dir).values():
        try:
            again = (datetime.fromisoformat(row["accepted_at"])
                     + timedelta(days=ASK_AGAIN_DAYS)).isoformat(timespec="seconds")
        except (KeyError, TypeError, ValueError):
            again = None
        rows.append({**row, "due_again_at": again, "current": not due(row, now)})
    return sorted(rows, key=lambda r: r.get("accepted_at") or "", reverse=True)
