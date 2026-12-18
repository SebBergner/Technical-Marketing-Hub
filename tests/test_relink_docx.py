"""scripts/relink_docx.py: a talk track's clip links point at the kit in the Hub."""
import importlib.util
import zipfile
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "relink_docx", Path(__file__).resolve().parent.parent / "scripts" / "relink_docx.py")
relink_docx = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(relink_docx)

HL = relink_docx.HYPERLINK
RELS = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
<Relationship Id="rId2" Type="{HL}" Target="clips/Market_1.1.mp4" TargetMode="External"/>
<Relationship Id="rId3" Type="{HL}" Target="clips/Market%201.2.mp4" TargetMode="External"/>
<Relationship Id="rId4" Type="{HL}" Target="https://www.ptc.com/?a=1&amp;b=2" TargetMode="External"/>
<Relationship Id="rId5" Type="{HL}" Target="clips/Market_1.1.mp4" TargetMode="External"/>
<Relationship Id="rId6" Type="{HL}" Target="mailto:someone@example.com" TargetMode="External"/>
</Relationships>"""
DOC = '<w:document><w:body><w:p><w:r><w:t>Market 1.1</w:t></w:r></w:p></w:body></w:document>'


def _docx(path):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", DOC)
        z.writestr("word/_rels/document.xml.rels", RELS)
        z.writestr("word/media/image1.png", b"\x89PNG not really")
    return path


def test_local_links_point_at_the_kit_and_nothing_else_changes(tmp_path):
    src, dst = _docx(tmp_path / "in.docx"), tmp_path / "out.docx"
    changes = relink_docx.relink(str(src), str(dst), "bobcat-xdp")
    base = "https://tmh.ptcxc.com/#/asset/bobcat-xdp/file?path="
    assert changes == [
        ("clips/Market_1.1.mp4", base + "clips/Market_1.1.mp4"),
        ("clips/Market%201.2.mp4", base + "clips/Market%201.2.mp4"),
        ("clips/Market_1.1.mp4", base + "clips/Market_1.1.mp4"),
    ]
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst) as b:
        assert [i.filename for i in a.infolist()] == [i.filename for i in b.infolist()]
        for name in a.namelist():
            if name != "word/_rels/document.xml.rels":
                assert a.read(name) == b.read(name), name
        rels = b.read("word/_rels/document.xml.rels").decode()
    assert 'Target="https://www.ptc.com/?a=1&amp;b=2"' in rels
    assert 'Target="mailto:someone@example.com"' in rels
    assert 'Target="styles.xml"' in rels
    assert rels.count(base) == 3
    assert "Target=\"clips/" not in rels


def test_a_dry_run_writes_nothing(tmp_path, capsys):
    src = _docx(tmp_path / "in.docx")
    assert relink_docx.main([str(src), "--kit-id", "bobcat-xdp", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "3 links (2 files), nothing written (dry run)" in out
    assert list(tmp_path.iterdir()) == [src]


def test_a_link_without_its_file_stops_the_run(tmp_path, capsys):
    src, dst = _docx(tmp_path / "in.docx"), tmp_path / "out.docx"
    clips = tmp_path / "clips.zip"
    with zipfile.ZipFile(clips, "w") as z:
        z.writestr("clips/Market_1.1.mp4", b"")
        z.writestr("__MACOSX/clips/._Market 1.2.mp4", b"")
    assert relink_docx.main([str(src), str(dst), "--kit-id", "k", "--files", str(clips)]) == 1
    assert "clips/Market 1.2.mp4" in capsys.readouterr().err
    assert not dst.exists()


def test_files_given_as_a_folder_pass_the_check(tmp_path):
    src, dst = _docx(tmp_path / "in.docx"), tmp_path / "out.docx"
    (tmp_path / "kit" / "clips").mkdir(parents=True)
    for name in ("Market_1.1.mp4", "Market 1.2.mp4"):
        (tmp_path / "kit" / "clips" / name).write_bytes(b"")
    files = relink_docx.known_files(str(tmp_path / "kit"))
    assert len(relink_docx.relink(str(src), str(dst), "k", files=files)) == 3
    assert dst.exists()


def test_the_original_is_never_overwritten(tmp_path):
    src = _docx(tmp_path / "in.docx")
    with pytest.raises(SystemExit):
        relink_docx.main([str(src), str(src), "--kit-id", "k"])


def test_another_hub_address(tmp_path):
    src = _docx(tmp_path / "in.docx")
    changes = relink_docx.relink(str(src), None, "bobcat-xdp", base="https://dev-tmh.ptcxc.com/")
    assert changes[0][1] == "https://dev-tmh.ptcxc.com/#/asset/bobcat-xdp/file?path=clips/Market_1.1.mp4"
