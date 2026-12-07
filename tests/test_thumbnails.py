"""SharePoint-hosted thumbnails go through the Hub (services/thumbnails.py,
2026-10-20): Lambo and Hill lost their pictures whenever the viewer's
browser had no SharePoint session."""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from backend.auth import AuthMode
from backend.config import settings
from backend.services import thumbnails
from tests.test_auth import easyauth_headers

HILL = ("https://ptccloud.sharepoint.com/_layouts/15/getpreview.ashx?path=%2Fsites%2FEXT-TDD"
        "%2FSiteAssets%2FSitePages%2FHill%20Helicopters%2FHillHelicopters.jpg")
ANN = easyauth_headers("ann@ptc.com")


def test_only_sharepoint_pictures_are_rewritten():
    assert thumbnails.public_url("hill", HILL) == "/api/assets/hill/thumbnail"
    consensus = "https://app.goconsensus.com/api/mps/media/abc"
    assert thumbnails.public_url("c1", consensus) == consensus
    assert thumbnails.public_url("x", None) is None


def test_the_file_address_behind_getpreview():
    assert thumbnails.direct_url(HILL) == ("https://ptccloud.sharepoint.com/sites/EXT-TDD/"
                                           "SiteAssets/SitePages/Hill%20Helicopters/HillHelicopters.jpg")
    cad = "https://ptccloud.sharepoint.com/sites/EXT-TDD/SiteAssets/CAD Model/Missile.png"
    assert thumbnails.direct_url(cad).endswith("/SiteAssets/CAD%20Model/Missile.png")


def test_a_path_encoded_twice_is_decoded_twice():
    """C4 (2026-12-07): Codebeamer Requirements Management's page picture."""
    twice = ("https://ptccloud.sharepoint.com/_layouts/15/getpreview.ashx?path="
             "%2Fsites%2FEXT-TDD%2FDemo%2520Catalog%2FCodebeamer%2520RM%2FDemo_CF.mp4")
    assert thumbnails.direct_url(twice) == ("https://ptccloud.sharepoint.com/sites/EXT-TDD/"
                                            "Demo%20Catalog/Codebeamer%20RM/Demo_CF.mp4")


SITE = "ptccloud.sharepoint.com,0f459eac-18a9-4935-8576-fe1b54cf2ae3,d9f0658b-1901-4567-9610-bec005f61aea"


def _by_id(site_guid):
    return ("https://ptccloud.sharepoint.com/_layouts/15/getpreview.ashx?guidSite=" + site_guid
            + "&guidWeb=d9f0658b190145679610bec005f61aea"
            "&guidFile=6c31ab4e3c8942f1a0b2c3d4e5f60718&clientType=modernWebPart")


class _Site:
    """A Graph client recording what it is asked for."""
    def __init__(self):
        self.asked = []

    def resolve_site(self, url):
        from backend.integrations.graph.client import SiteRef
        return SiteRef(site_id=SITE)

    def _request(self, method, path, params=None):
        self.asked.append(path)
        return {"id": "item", "parentReference": {"driveId": "drive"}}

    def thumbnails(self, drive_id, item_id):
        return []


def test_a_picture_named_by_file_id_is_read_from_site_assets():
    """C4: nine kits' page pictures are getpreview links by file id, which
    /shares cannot resolve; the Site Assets item with that id can."""
    graph = _Site()
    thumbnails.fetch(graph, _by_id("0f459eac18a949358576fe1b54cf2ae3"))
    assert graph.asked == [f"/sites/{SITE}/lists/Site Assets/items/"
                           "6c31ab4e-3c89-42f1-a0b2-c3d4e5f60718/driveItem"]


def test_a_picture_on_another_site_is_missing_without_asking():
    graph = _Site()
    assert thumbnails.fetch(graph, _by_id("e619d2ce4ab3428bbd90f44de6222448")) is None
    assert graph.asked == []


@pytest.fixture
def client(tmp_path, monkeypatch):
    from app import app
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    monkeypatch.setattr(settings, "auth_mode", AuthMode.EASYAUTH.value)
    monkeypatch.setattr(settings, "admin_username", "")
    monkeypatch.setattr(settings, "admin_password", "")
    (tmp_path / "mirror").mkdir()
    (tmp_path / "mirror" / "sharepoint.json").write_text(json.dumps([
        {"id": "hill", "type": "vdk", "title": "Hill Helicopters", "products": ["Windchill"],
         "thumbnail_url": HILL},
        {"id": "plain", "type": "vdk", "title": "No picture", "products": ["Windchill"]}]),
        encoding="utf-8")
    return TestClient(app, base_url="http://localhost")


def test_cards_get_the_hub_address_and_the_hub_serves_the_picture(client, monkeypatch, tmp_path):
    calls = []

    def fake_fetch(graph, url):
        calls.append(url)
        return b"\xff\xd8jpeg", "image/jpeg"
    monkeypatch.setattr(thumbnails, "fetch", fake_fetch)
    monkeypatch.setattr("backend.integrations.graph.client.get_graph_client", lambda: object())

    page = client.get("/api/assets/hill", headers=ANN).json()
    assert page["thumbnail_url"] == "/api/assets/hill/thumbnail"
    r = client.get("/api/assets/hill/thumbnail", headers=ANN)
    assert (r.status_code, r.headers["content-type"], r.content) == (200, "image/jpeg", b"\xff\xd8jpeg")
    assert "private" in r.headers["cache-control"]
    client.get("/api/assets/hill/thumbnail", headers=ANN)
    assert calls == [HILL], "the second view comes from the cache"
    assert list((tmp_path / "mirror" / "private" / "thumbs").glob("*.bin"))

    assert client.get("/api/assets/plain/thumbnail", headers=ANN).status_code == 404
    assert client.get("/api/assets/nope/thumbnail", headers=ANN).status_code == 404


def test_sharepoint_unreachable_means_404_so_the_card_shows_its_cover(client, monkeypatch):
    def broken(graph, url):
        raise RuntimeError("Graph is down")
    monkeypatch.setattr(thumbnails, "fetch", broken)
    monkeypatch.setattr("backend.integrations.graph.client.get_graph_client", lambda: object())
    assert client.get("/api/assets/hill/thumbnail", headers=ANN).status_code == 404


def test_warming_fetches_each_picture_once(client, monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(thumbnails, "fetch",
                        lambda graph, url: calls.append(url) or (b"img", "image/png"))
    from backend.deps import build_repo
    repo = build_repo()
    assert thumbnails.warm(repo, client=object()) == 1
    assert thumbnails.warm(repo, client=object()) == 0, "fresh in the cache"
    assert calls == [HILL]


def test_a_missing_picture_is_not_asked_for_on_every_view(client, monkeypatch):
    calls = []
    monkeypatch.setattr(thumbnails, "fetch", lambda graph, url: calls.append(url))
    monkeypatch.setattr("backend.integrations.graph.client.get_graph_client", lambda: object())
    for _ in range(3):
        assert client.get("/api/assets/hill/thumbnail", headers=ANN).status_code == 404
    assert calls == [HILL], "remembered as missing for MISS_HOURS"


def _view_three_times(client, monkeypatch, fetch):
    calls = []

    def counted(graph, url):
        calls.append(url)
        return fetch(graph, url)
    monkeypatch.setattr(thumbnails, "fetch", counted)
    monkeypatch.setattr("backend.integrations.graph.client.get_graph_client", lambda: object())
    for _ in range(3):
        assert client.get("/api/assets/hill/thumbnail", headers=ANN).status_code == 404
    return calls


def test_a_failed_fetch_is_asked_again_after_minutes_not_hours(client, monkeypatch):
    """C2 (2026-12-07): one error on 2026-11-29 kept creo-ai-advise on its
    cover for six hours, as if SharePoint had no picture."""
    def down(graph, url):
        raise RuntimeError("Graph is down")
    assert _view_three_times(client, monkeypatch, down) == [HILL], \
        "held off for RETRY_MINUTES"
    monkeypatch.setattr(thumbnails, "RETRY_MINUTES", 0)
    assert _view_three_times(client, monkeypatch, down) == [HILL] * 3, \
        "and not remembered as missing"


def test_a_refused_picture_is_held_off_for_hours(client, monkeypatch):
    """A 403 (Site Assets the app may not read, D20) will not change in minutes."""
    from backend.integrations.graph.client import GraphPermissionError

    def refused(graph, url):
        raise GraphPermissionError("403 from Graph")
    monkeypatch.setattr(thumbnails, "RETRY_MINUTES", 0)
    assert _view_three_times(client, monkeypatch, refused) == [HILL]


def test_a_picture_fetched_after_a_failure_clears_the_marker(client, monkeypatch, tmp_path):
    def down(graph, url):
        raise RuntimeError("Graph is down")
    _view_three_times(client, monkeypatch, down)
    monkeypatch.setattr(thumbnails, "RETRY_MINUTES", 0)
    monkeypatch.setattr(thumbnails, "fetch", lambda graph, url: (b"\xff\xd8jpeg", "image/jpeg"))
    assert client.get("/api/assets/hill/thumbnail", headers=ANN).status_code == 200
    thumbs = tmp_path / "mirror" / "private" / "thumbs"
    assert not list(thumbs.glob("*.retry")) and not list(thumbs.glob("*.miss"))


class _Response:
    def __init__(self, status, content=b"img"):
        self.status_code, self.content, self.headers = status, content, {}


class _Graph:
    """Enough of a Graph client for fetch(): the item, its thumbnail set,
    and the download answering `status`."""
    def __init__(self, status):
        outer = self

        class Http:
            def get(self, url):
                return _Response(outer.status)
        self.status, self._client = status, Http()

    def _request(self, method, path, params=None):
        return {"id": "i", "parentReference": {"driveId": "d"}}

    def thumbnails(self, drive_id, item_id):
        return [{"large": {"url": "https://example.invalid/t.jpg"}}]


@pytest.mark.parametrize("status", [403, 404, 410])
def test_a_download_the_file_lacks_is_missing(status):
    assert thumbnails.fetch(_Graph(status), HILL) is None


@pytest.mark.parametrize("status", [429, 500, 503])
def test_a_download_that_failed_is_not_missing(status):
    with pytest.raises(thumbnails.FetchFailed):
        thumbnails.fetch(_Graph(status), HILL)


def test_a_viewer_never_queues_behind_sharepoint(client, monkeypatch):
    """All fetch slots taken: a quick 404 (the card's cover) and a warm-up."""
    warmed = []
    monkeypatch.setattr(thumbnails, "warm_soon", lambda repo: warmed.append(1))
    monkeypatch.setattr("backend.integrations.graph.client.get_graph_client", lambda: object())
    for _ in range(thumbnails.SLOTS):
        thumbnails._slots.acquire()
    try:
        r = client.get("/api/assets/hill/thumbnail", headers=ANN)
    finally:
        for _ in range(thumbnails.SLOTS):
            thumbnails._slots.release()
    assert (r.status_code, r.headers["cache-control"], warmed) == (404, "no-store", [1])
