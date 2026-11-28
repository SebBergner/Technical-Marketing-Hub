"""The shared visual basics, static/css/base.css (WS-K, 2026-11-28).

Admin, Content health and Migration take their colours, type and controls
from base.css, so the file has to load first (each page's own stylesheet
overrides it) and under the build's prefix like every other asset. And it
must stay safe for the Hub to link later: outside the token blocks, every
rule is scoped to <body class="tool-page">, so no bare button/table/label
rule can reach the Hub's markup.
"""
from __future__ import annotations

import os
import re

import pytest
from fastapi.testclient import TestClient

import app as app_module
from backend import static_delivery

BASE = os.path.join(static_delivery.STATIC_DIR, "css", "base.css")
TOOL_PAGES = {"/admin": "admin.css", "/content-health": "admin.css", "/migration": "migration.css"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(static_delivery, "current_token", lambda: "42")
    return TestClient(app_module.app)


@pytest.mark.parametrize("page,own", TOOL_PAGES.items())
def test_tool_pages_load_base_css_first_under_the_builds_prefix(client, page, own):
    html = client.get(page).text
    sheets = re.findall(r'<link rel="stylesheet" href="([^"]+)"', html)
    assert sheets == ["/static/v42/css/base.css", f"/static/v42/css/{own}"]
    assert '<body class="tool-page">' in html


@pytest.mark.parametrize("page", TOOL_PAGES)
def test_tool_pages_carry_no_palette_of_their_own(client, page):
    """The palette lives in base.css; a page redefining --bg or --ink would
    quietly fork the look again."""
    html = client.get(page).text
    assert not re.search(r"--(bg|ink|surface|green)\s*:", html)


def test_base_css_is_served_and_cacheable_under_the_prefix(client):
    r = client.get("/static/v42/css/base.css")
    assert r.status_code == 200
    assert "immutable" in r.headers["cache-control"]


def _rules(css: str):
    """(selector, body) for every rule, with @media blocks unwrapped."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"@media[^{]*\{", "", css)
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        yield " ".join(m.group(1).split()), m.group(2)


def test_base_css_rules_are_tokens_or_scoped_to_tool_pages():
    with open(BASE, encoding="utf-8") as fh:
        css = fh.read()
    for selector, body in _rules(css):
        if selector.startswith(":root"):
            decls = [d.strip() for d in body.split(";") if d.strip()]
            assert all(d.startswith("--") or d.startswith("color-scheme") for d in decls), selector
            continue
        for part in _top_level(selector):
            assert part.startswith((":where(.tool-page", ":where(body.tool-page")), \
                f"unscoped rule in base.css: {selector}"


def _top_level(selector: str):
    """The selector list split at its own commas, not those inside :where()."""
    depth, start = 0, 0
    for i, ch in enumerate(selector):
        depth += ch == "("
        depth -= ch == ")"
        if ch == "," and depth == 0:
            yield selector[start:i].strip()
            start = i + 1
    yield selector[start:].strip()


def test_hub_loads_base_css_before_hub_css(client):
    """The Hub takes its --orion-* tokens from base.css too (WS-L,
    2026-11-28); it keeps its own components, so no tool-page body class."""
    html = client.get("/").text
    sheets = re.findall(r'<link rel="stylesheet" href="([^"]+)"', html)
    assert sheets == ["/static/v42/css/base.css", "/static/v42/css/hub.css"]
    assert 'class="tool-page"' not in html


def test_hub_css_does_not_redefine_the_orion_palette():
    """One palette: a second --orion-* definition in hub.css would win by
    source order and quietly fork the Hub from the tool pages."""
    path = os.path.join(static_delivery.STATIC_DIR, "css", "hub.css")
    with open(path, encoding="utf-8") as fh:
        css = re.sub(r"/\*.*?\*/", "", fh.read(), flags=re.S)
    assert not re.search(r"--orion-[\w-]+\s*:", css)
