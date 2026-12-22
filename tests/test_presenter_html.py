"""An XDK's presenter view drawn from its interactive script (2026-12-22):
services/presenter_html.py and the routes' choice between it and the Word
script. The zip's own script never runs; its data is drawn by the Hub. Graph
is a fake here."""
from __future__ import annotations

import json
import zipfile
from io import BytesIO
from types import SimpleNamespace as NS

import pytest

from backend.models import ResourceKind
from backend.services import presenter_html as ph
from backend.services import presenter_view as pv
from tests.test_presenter_view import PNG, STAFF, get, previews, talk_track
from tests.test_presenter_view import client, graph, repo  # noqa: F401  (fixtures)

DATA = {
    "sections": [
        {"n": "0", "title": "Introduction", "nav": "Nothing playing <b>yet</b>.", "screen": None,
         "dur": 120, "tiles": [
             {"ref": "0.1", "t": "Hello", "dur": 60, "edge": True, "persona": None, "move": None,
              "prompt": None, "say": ["Before we start <script>alert(1)</script>."],
              "screens": [{"file": "start.webp", "note": "Start screen"}], "clips": [],
              "products": []}]},
        {"n": "1", "title": "Market <Research>", "nav": "Left nav: Market.",
         "screen": {"file": "market.jpg", "note": "Market screen"}, "dur": 90, "tiles": [
             {"ref": "1.1", "t": "Service History", "dur": 40, "edge": False,
              "persona": "Service Operations",
              "move": '<em class="beat">[tap Market]</em> So let me <a href="javascript:x()">open</a> it.',
              "prompt": {"l": "Read this aloud", "q": "Analyze \"service\" history"},
              "say": ['One <em onclick="x()">paragraph</em>.'],
              "screens": [],
              "clips": [{"file": "Market_1.1", "path": "Market/1.1.mp4", "secs": 1, "note": "List",
                         "poster": "posters/Market_1.1.jpg"},
                        {"file": "Market_9.9", "path": "Market/9.9.mp4", "secs": 12}],
              "products": [{"n": "ServiceMax", "ext": False}, {"n": "Partner", "ext": True}]},
             {"ref": "1.2", "t": "Fleet", "dur": 30, "clips": [{"file": "Market_1.2", "secs": 13}],
              "say": ["Two."]}]},
    ],
    "total": 210, "words": 4289, "clipSecs": 26,
}

PAGE = ('<!doctype html><html><head><title>Talk track</title><style>body{}</style>'
        '<div class="inner"><header><h1>Bobcat talk track</h1><p>The script.</p></header>'
        '<div class="stage"><img src="setup.png" onerror="x()"><p>Stage <em class="beat">[rotate]</em>'
        '</p></div><main><div id="sections"></div><table id="budget"></table></main>'
        '<script type="application/json" id="data">{data}</script>'
        '<script>document.write("never")</script>')


def package(data=DATA, prefix="Bobcat-IPL/") -> bytes:
    out = BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr(prefix + "README.txt", "read me")
        # As the generator writes it: "<" escaped, so no "</script>" ends the block early.
        blob = json.dumps(data).replace("<", "\\u003c")
        z.writestr(prefix + "Talk_Track.html", PAGE.replace("{data}", blob))
        for name in ("setup.png", "posters/Market_1.1.jpg", "screens/start.webp",
                     "screens/market.jpg"):
            z.writestr(prefix + name, PNG)
        z.writestr(prefix + "clips/Market_1.1.mp4", b"mp4")
    return out.getvalue()


CLIPS = [NS(name="Market_1.1.mp4", subfolder="clips", item_id="C-1", kind=ResourceKind.VIDEO),
         NS(name="Market_1.2.mp4", subfolder="clips", item_id="C-2", kind=ResourceKind.VIDEO)]


@pytest.fixture
def page(tmp_path):
    return ph.build(str(tmp_path), "k", package(), asset_id="bobcat-xdk", item_id="Z",
                    clips=pv.clip_index(CLIPS))


# ─────────────────────────────────────────────────────────── drawing

def test_the_data_is_drawn_section_by_section_tile_by_tile(page):
    h = page["html"]
    assert page["source"] == "html" and page["page"] == "Talk_Track.html"
    assert page["sections"] == 2 and page["tiles"] == 3
    assert 'data-to="tt-s1"' in h and 'id="tt-s1"' in h          # contents → section
    assert "Market &lt;Research&gt;" in h                          # every field escaped
    assert '<span class="tt-persona">Service Operations</span>' in h
    assert "<q>Analyze &quot;service&quot; history</q>" in h
    assert '<span class="tt-prod tt-prod--ext">Partner</span>' in h
    assert "Spoken words <b>4,289</b>" in h and "Tiles <b>3</b>" in h
    assert h.index("Service History") < h.index("Fleet")


def test_clips_play_the_kits_own_files(page):
    h = page["html"]
    assert 'class="tt-clip tt-shot" href="#/asset/bobcat-xdk/file/C-1"' in h
    assert 'data-clip="C-1" data-name="Market_1.1.mp4"' in h and 'data-clip="C-2"' in h
    assert page["clip_links"] == 2 and page["clips"] == 2
    assert page["missing"] == ["clips/Market_9.9.mp4"]
    assert "tt-shot--missing" in h and 'data-clip="Market_9.9' not in h


def test_a_clip_is_found_by_its_name_anywhere_in_the_kit(tmp_path):
    elsewhere = [NS(name="Market_1.1.mp4", subfolder="videos/clips", item_id="V-1",
                    kind=ResourceKind.VIDEO)]
    p = ph.build(str(tmp_path), "k", package(), asset_id="k", item_id="Z",
                 clips=pv.clip_index(elsewhere))
    assert 'data-clip="V-1"' in p["html"]


def test_nothing_of_its_script_runs(page):
    h = page["html"]
    assert "<script" not in h and "javascript:" not in h and "onclick" not in h
    assert "onerror" not in h and "never" not in h and "<style" not in h
    assert "Talk track</" not in h                                 # <title> dropped
    assert "alert(1)" not in h                                     # a <script> in a field
    assert "Nothing playing &lt;b&gt;yet&lt;/b&gt;." in h          # nav is plain text
    assert '<em class="tt-beat">[tap Market]</em> So let me open it.' in h
    assert "One <em>paragraph</em>." in h


def test_its_own_introduction_is_kept_up_to_its_sections(page):
    h = page["html"]
    assert "<h1>Bobcat talk track</h1>" in h and '<em class="tt-beat">[rotate]</em>' in h
    assert 'id="budget"' not in h


def test_pictures_come_from_the_zip_and_are_served_apart(page, tmp_path):
    h = page["html"]
    assert "data:" not in h
    # setup.png, start.webp, market.jpg, the poster: each once, in order met
    assert len(page["images"]) == 4
    assert h.count('/api/assets/bobcat-xdk/presenter/Z/img/') == 4
    assert pv.image(str(tmp_path), "k", 0) == ("image/png", PNG)


def test_a_path_outside_the_page_folder_is_never_read():
    z = ph._Zip(package())
    assert z.image("../../etc/passwd") is None and z.image("/setup.png") is None
    assert z.image("https://x/setup.png") is None and z.image("README.txt") is None
    assert z.image("setup.png")[0] == "image/png"


@pytest.mark.parametrize("blob", [
    b"not a zip",
    package(data={"no": "sections"}),
    package(data={"sections": []}),
])
def test_a_zip_without_its_data_is_not_a_talk_track(tmp_path, blob):
    with pytest.raises(ph.NotATalkTrack):
        ph.build(str(tmp_path), "k", blob, asset_id="k", item_id="Z", clips={})


def test_a_clip_added_later_draws_the_page_again():
    zip_file = NS(item_id="Z", size_bytes=1, modified_at="t")
    one = ph.cache_key("k", zip_file, pv.clip_index(CLIPS[:1]))
    two = ph.cache_key("k", zip_file, pv.clip_index(CLIPS))
    assert one != two


def test_only_a_zip_in_the_interactive_script_folder_counts():
    yes = NS(extension="zip", subfolder="Interactive script (HTML)", item_id="Z")
    assert ph.is_package(yes)
    assert not ph.is_package(NS(extension="zip", subfolder="", item_id="Z"))
    assert not ph.is_package(NS(extension="zip", subfolder="app", item_id="Z"))
    assert not ph.is_package(NS(extension="html", subfolder="Interactive script (HTML)", item_id="Z"))


# ─────────────────────────────────────────────────────────── routes

@pytest.fixture
def kit(repo):  # noqa: F811
    """The Word-script kit of test_presenter_view, with an interactive script added."""
    path = f"{repo.mirror_dir}/sharepoint.json"
    rows = json.loads(open(path, encoding="utf-8").read())
    rows[0]["resources"].append(
        {"name": "Bobcat-IPL_Interactive-Script.zip", "kind": "dataset", "extension": "zip",
         "subfolder": "Interactive script (HTML)", "item_id": "ZIP", "size_bytes": 100,
         "modified_at": "2026-12-18T10:00:00Z"})
    open(path, "w", encoding="utf-8").write(json.dumps(rows))
    from backend.repositories.json_repo import JsonAssetRepository
    return JsonAssetRepository(repo.mirror_dir.rsplit("mirror", 1)[0])


@pytest.fixture
def graph_of(graph):  # noqa: F811
    """The fake serves the zip for ZIP and the Word file for anything else."""
    blobs = {"ZIP": package()}
    graph.asked = []

    def download(drive_id, item_id, max_bytes):
        graph.downloads += 1
        graph.asked.append(item_id)
        return blobs.get(item_id) or talk_track()
    graph.download_bytes = download
    graph.blobs = blobs
    return graph


def test_the_view_opens_on_the_interactive_script(client, kit, graph_of):  # noqa: F811
    r = get(client, STAFF, "/api/assets/bobcat-xdp/presenter/ZIP")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["source"] == "html" and d["item_id"] == "ZIP"
    assert d["file"] == "Bobcat-IPL_Interactive-Script.zip"
    assert 'data-clip="C-1"' in d["html"] and "tt-xdp" in d["html"]
    get(client, STAFF, "/api/assets/bobcat-xdp/presenter/ZIP")
    assert graph_of.asked == ["ZIP"]                              # drawn once, then cached
    events = previews(kit)
    assert len(events) == 2 and events[0]["file"] == "Bobcat-IPL_Interactive-Script.zip"
    img = get(client, STAFF, "/api/assets/bobcat-xdp/presenter/ZIP/img/0")
    assert img.status_code == 200 and img.content == PNG


def test_without_a_talk_track_it_falls_back_to_word_once(client, kit, graph_of):  # noqa: F811
    graph_of.blobs["ZIP"] = package(data={"no": "sections"})
    r = get(client, STAFF, "/api/assets/bobcat-xdp/presenter/ZIP")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["source"] == "docx" and d["item_id"] == "DOC"
    assert d["file"] == "Bobcat_IPL_Talk_Track.docx"
    get(client, STAFF, "/api/assets/bobcat-xdp/presenter/ZIP")
    assert graph_of.asked == ["ZIP", "DOC"]                       # neither asked again
    assert [e["file"] for e in previews(kit)] == ["Bobcat_IPL_Talk_Track.docx"] * 2


def test_another_zip_is_still_refused(client, kit):  # noqa: F811
    path = f"{kit.mirror_dir}/sharepoint.json"
    rows = json.loads(open(path, encoding="utf-8").read())
    rows[0]["resources"].append({"name": "Kit.zip", "kind": "dataset", "extension": "zip",
                                 "item_id": "KITZIP"})
    open(path, "w", encoding="utf-8").write(json.dumps(rows))
    assert get(client, STAFF, "/api/assets/bobcat-xdp/presenter/KITZIP").status_code == 415
