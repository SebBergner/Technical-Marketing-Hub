"""An Enablement Kit's presenter view (2026-12-21): services/presenter_view.py
and its routes. The script is drawn by the Hub, cleaned to a short list of
tags; its links to the kit's clips play beside it. Opening the view counts
once, the clips nothing (Liwei, 2026-12-21). Graph is a fake here."""
from __future__ import annotations

import base64
import json
import zipfile
from io import BytesIO
from types import SimpleNamespace as NS

import pytest
from fastapi.testclient import TestClient

from backend.auth import AuthMode
from backend.config import settings
from backend.models import ResourceKind
from backend.repositories.json_repo import JsonAssetRepository
from backend.routers.graph import require_client
from backend.services import enablement_kits as ek
from backend.services import presenter_view as pv
from tests.test_auth import easyauth_headers

ADMIN, STAFF, PARTNER = "boss@ptc.com", "someone@ptc.com", "p@partner.it"
HUB = "https://tmh.ptcxc.com/#/asset/bobcat-xdp/file?path=clips/Market_1.2.mp4"
HL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"
IMG = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"
PNG = base64.b64decode(  # 1x1 transparent PNG
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")

W = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
     'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
     'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
     'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
     'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')


def _run(text):
    return f'<w:r><w:t xml:space="preserve">{text}</w:t></w:r>'


def _link(rid, text):
    return f'<w:hyperlink r:id="{rid}">{_run(text)}</w:hyperlink>'


PICTURE = ('<w:r><w:drawing><wp:inline><wp:extent cx="9525" cy="9525"/><wp:docPr id="1" name="p" descr="tile"/>'
           '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
           '<pic:pic><pic:nvPicPr><pic:cNvPr id="1" name="p"/><pic:cNvPicPr/></pic:nvPicPr>'
           '<pic:blipFill><a:blip r:embed="rImg"/></pic:blipFill><pic:spPr/></pic:pic>'
           '</a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')


def talk_track() -> bytes:
    body = "".join([
        f'<w:p><w:hyperlink w:anchor="_Toc1">{_run("1 Market")}</w:hyperlink></w:p>',
        f'<w:p><w:bookmarkStart w:id="0" w:name="_Toc1"/>{_run("Market")}<w:bookmarkEnd w:id="0"/></w:p>',
        f'<w:p><w:hyperlink r:id="rClip">{PICTURE}</w:hyperlink></w:p>',
        f'<w:p>{_link("rClip", "Play clip: Market/1.1.mp4")}</w:p>',
        f'<w:p>{_link("rHub", "Play clip: Market/1.2.mp4")}</w:p>',
        f'<w:p>{_link("rGone", "Play clip: Market/9.9.mp4")}</w:p>',
        f'<w:p>{_link("rJs", "click me")}</w:p>',
        f'<w:p>{_link("rWeb", "PTC")}</w:p>',
        f'<w:p>{_link("rOther", "another kit")}</w:p>',
        '<w:tbl><w:tr><w:tc><w:p>' + _run("Tile") + '</w:p></w:tc><w:tc><w:p>'
        + _run("&lt;script&gt;alert(1)&lt;/script&gt;") + '</w:p></w:tc></w:tr></w:tbl>',
    ])
    rels = "".join(
        f'<Relationship Id="{rid}" Type="{HL}" Target="{t}" TargetMode="External"/>'
        for rid, t in [("rClip", "clips/Market_1.1.mp4"), ("rHub", HUB.replace("&", "&amp;")),
                       ("rGone", "clips/Market_9.9.mp4"), ("rJs", "javascript:alert(1)"),
                       ("rWeb", "https://www.ptc.com/"),
                       ("rOther", "https://tmh.ptcxc.com/#/asset/hill/file?path=clips/Market_1.1.mp4")])
    rels += f'<Relationship Id="rImg" Type="{IMG}" Target="media/image1.png"/>'
    out = BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
                   '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr("_rels/.rels",
                   '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr("word/document.xml", f'<?xml version="1.0" encoding="UTF-8"?><w:document {W}><w:body>{body}</w:body></w:document>')
        z.writestr("word/_rels/document.xml.rels",
                   f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{rels}</Relationships>')
        z.writestr("word/media/image1.png", PNG)
    return out.getvalue()


CLIPS = [NS(name="Market_1.1.mp4", subfolder="clips", item_id="C-1", kind=ResourceKind.VIDEO),
         NS(name="Market_1.2.mp4", subfolder="clips", item_id="C-2", kind=ResourceKind.VIDEO)]


# ─────────────────────────────────────────────────────────── conversion

@pytest.fixture
def page(tmp_path):
    return pv.build(str(tmp_path), "k", talk_track(), asset_id="bobcat-xdp", item_id="DOC",
                    base_folder="", clips=pv.clip_index(CLIPS))


def test_both_spellings_of_a_clip_link_play_the_kits_clip(page):
    h = page["html"]
    assert 'data-clip="C-1"' in h and 'data-clip="C-2"' in h
    assert 'href="#/asset/bobcat-xdp/file/C-1"' in h
    assert page["clip_links"] == 3 and page["clips"] == 2


def test_a_link_to_a_file_not_in_the_kit_is_named_and_left_as_text(page):
    assert page["missing"] == ["clips/Market_9.9.mp4"]
    assert "Play clip: Market/9.9.mp4" in page["html"]
    assert "Market_9.9" not in page["html"]


def test_another_kits_link_is_not_this_kits_clip(page):
    """It stays a web link to that kit, in a new tab, not a clip played here."""
    h = page["html"]
    other = 'href="https://tmh.ptcxc.com/#/asset/hill/file?path=clips/Market_1.1.mp4" target="_blank"'
    assert other in h
    assert h.count('class="tt-clip"') == 3


def test_nothing_runs_and_only_web_links_leave(page):
    h = page["html"]
    assert "javascript:" not in h and "<script" not in h
    assert "&lt;script&gt;" in h                         # the text, shown as text
    assert 'href="https://www.ptc.com/" target="_blank" rel="noopener noreferrer"' in h


def test_the_table_of_contents_scrolls_inside_the_script(page):
    h = page["html"]
    assert 'data-to="tt-_Toc1"' in h and 'id="tt-_Toc1"' in h
    assert 'href="#_Toc1"' not in h                     # never seen by the Hub's router


def test_pictures_are_served_apart_not_inlined(page, tmp_path):
    h = page["html"]
    assert "data:" not in h
    assert '<img src="/api/assets/bobcat-xdp/presenter/DOC/img/0"' in h
    assert pv.image(str(tmp_path), "k", 0) == ("image/png", PNG)
    assert pv.image(str(tmp_path), "k", 1) is None


def test_the_cleaner_keeps_its_list_and_drops_the_rest():
    raw = ('<p onclick="x()" style="color:red">a<iframe src="x">b</iframe>'
           '<a href="#ok" onmouseover="y()">c</a><img src="img:0" onerror="z()"></p>'
           '<div><td colspan="2" class="q">d</td></div><a href="vbscript:x">e</a>')
    out, _ = pv.clean(raw, asset_id="k", base_folder="", clips={},
                      image_url=lambda s: "/i/0" if s == "img:0" else None)
    assert out == ('<p>a<a data-to="tt-ok" role="link" tabindex="0" class="tt-anchor">c</a>'
                   '<img src="/i/0" alt="" loading="lazy"></p><td colspan="2">d</td>e')


def test_a_relative_link_is_read_from_the_scripts_own_folder():
    clips = pv.clip_index(CLIPS)
    out, facts = pv.clean('<a href="../clips/Market_1.1.mp4">x</a>', asset_id="k",
                          base_folder="script", clips=clips, image_url=lambda s: None)
    assert facts["clips"] == 1
    out, facts = pv.clean('<a href="../../etc/passwd">x</a>', asset_id="k",
                          base_folder="script", clips=clips, image_url=lambda s: None)
    assert out == "x" and facts["clips"] == 0


# ─────────────────────────────────────────────────────────── routes

class FakeGraph:
    """Only what the routes ask of Graph: the drive, a script's bytes, a clip's URL."""

    def __init__(self):
        self.downloads = 0

    def resolve_site(self, *a, **k):
        return NS(site_id="S", web_url="https://x.sharepoint.com/sites/s")

    def find_drive(self, site_id, name):
        return NS(drive_id="D")

    def download_bytes(self, drive_id, item_id, max_bytes):
        self.downloads += 1
        return talk_track()

    def download_url(self, drive_id, item_id):
        return f"https://signed.example/{item_id}"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    (tmp_path / "mirror").mkdir()
    files = [{"name": "Bobcat_IPL_Talk_Track.docx", "kind": "document", "extension": "docx",
              "item_id": "DOC", "size_bytes": 10, "modified_at": "2026-12-18T10:00:00Z"},
             {"name": "Notes.pdf", "kind": "document", "extension": "pdf", "item_id": "PDF"},
             {"name": "Market_1.1.mp4", "kind": "video", "subfolder": "clips", "item_id": "C-1"},
             {"name": "Market_1.2.mp4", "kind": "video", "subfolder": "clips", "item_id": "C-2"}]
    rows = [{"id": "bobcat-xdp", "type": "enablement_kit", "title": "Bobcat XDP",
             "products": ["Creo"], "source_item_id": "F-XDP", "resources": files},
            {"id": "bobcat-ipl", "type": "vdk", "title": "Bobcat IPL", "products": ["Creo"],
             "source_item_id": "F-IPL", "customer_facing": True,
             "resources": [{"name": "Script.docx", "kind": "document", "extension": "docx",
                            "item_id": "I-DOC"}]}]
    (tmp_path / "mirror" / "sharepoint.json").write_text(json.dumps(rows), encoding="utf-8")
    r = JsonAssetRepository(str(tmp_path))
    r.set_hub_settings("user:" + ADMIN, **{ek.SWITCH: True})
    return r


@pytest.fixture
def graph(monkeypatch):
    fake = FakeGraph()
    monkeypatch.setattr("backend.integrations.graph.client.get_graph_client", lambda: fake)
    return fake


@pytest.fixture
def client(repo, graph, monkeypatch):
    from app import app
    monkeypatch.setattr(settings, "auth_mode", AuthMode.EASYAUTH.value)
    monkeypatch.setattr(settings, "admin_username", "")
    monkeypatch.setattr(settings, "admin_password", "")
    monkeypatch.setattr(settings, "hub_admin_emails", ADMIN)
    app.dependency_overrides[require_client] = lambda: graph
    yield TestClient(app, base_url="http://localhost")
    app.dependency_overrides.clear()


def get(client, who, url, **kw):
    return client.get(url, headers=easyauth_headers(who), **kw)


def previews(repo):
    path = repo.mirror_dir.replace("mirror", "owned")
    try:
        lines = open(f"{path}/usage_events.jsonl", encoding="utf-8").read().splitlines()
    except OSError:
        return []
    return [e for e in map(json.loads, lines) if e.get("event") == "preview"]


def test_the_view_is_counted_once_per_opening_and_converted_once(client, repo, graph):
    r = get(client, STAFF, "/api/assets/bobcat-xdp/presenter/DOC")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["file"] == "Bobcat_IPL_Talk_Track.docx" and d["clips"] == 2
    assert 'data-clip="C-1"' in d["html"]
    assert r.headers["cache-control"] == "private, no-store"
    get(client, STAFF, "/api/assets/bobcat-xdp/presenter/DOC")
    assert graph.downloads == 1                          # the second came from the cache
    events = previews(repo)
    assert len(events) == 2
    assert events[0]["source"] == "presenter" and events[0]["file"] == "Bobcat_IPL_Talk_Track.docx"


def test_its_clips_and_pictures_count_nothing(client, repo):
    get(client, STAFF, "/api/assets/bobcat-xdp/presenter/DOC")
    clip = get(client, STAFF, "/api/assets/bobcat-xdp/files/C-1/clip", follow_redirects=False)
    assert clip.status_code == 302 and clip.headers["location"] == "https://signed.example/C-1"
    img = get(client, STAFF, "/api/assets/bobcat-xdp/presenter/DOC/img/0")
    assert img.status_code == 200 and img.content == PNG and img.headers["content-type"] == "image/png"
    assert len(previews(repo)) == 1


def test_only_a_kits_word_script_and_only_its_videos(client):
    assert get(client, STAFF, "/api/assets/bobcat-ipl/presenter/I-DOC").status_code == 404
    assert get(client, STAFF, "/api/assets/bobcat-xdp/presenter/PDF").status_code == 415
    assert get(client, STAFF, "/api/assets/bobcat-xdp/presenter/NOPE").status_code == 404
    assert get(client, STAFF, "/api/assets/bobcat-xdp/files/DOC/clip",
               follow_redirects=False).status_code == 415
    assert get(client, STAFF, "/api/assets/bobcat-ipl/files/I-DOC/clip",
               follow_redirects=False).status_code == 404


def test_a_partner_never_reaches_it(client):
    for url in ("/api/assets/bobcat-xdp/presenter/DOC", "/api/assets/bobcat-xdp/presenter/DOC/img/0",
                "/api/assets/bobcat-xdp/files/C-1/clip"):
        assert get(client, PARTNER, url, follow_redirects=False).status_code == 404, url


def test_switched_off_only_administrators_open_it(client, repo):
    repo.set_hub_settings("user:" + ADMIN, **{ek.SWITCH: False})
    assert get(client, STAFF, "/api/assets/bobcat-xdp/presenter/DOC").status_code == 404
    assert get(client, ADMIN, "/api/assets/bobcat-xdp/presenter/DOC").status_code == 200


def test_a_file_that_is_not_word_inside_is_refused_with_words(client, graph):
    graph.download_bytes = lambda *a, **k: b"not a zip"
    r = get(client, STAFF, "/api/assets/bobcat-xdp/presenter/DOC")
    assert r.status_code == 422 and "Word" in r.json()["detail"]
