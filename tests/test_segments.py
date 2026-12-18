"""Every segment a demo is under (2026-12-18).

SharePoint's Segment column is a multi-choice; the XDP kits tick ALM, CAD, PLM
and SLM. The Hub kept only the first: the page, the tags, the filter and the
counts all said "ALM". `segment` stays the first, for what needs exactly one
(whose owners a feedback report goes to).
"""
from __future__ import annotations

from datetime import date

import pytest

from backend.models import Asset, AssetType
from backend.repositories.base import AssetQuery
from backend.repositories.json_repo import JsonAssetRepository
from backend.services import consensus_overrides, content_dashboard, metadata_edit

XDP = ["ALM", "CAD", "PLM", "SLM"]


def kit(asset_id, segments, **kw):
    return Asset(id=asset_id, type=AssetType.LDK, title=asset_id, products=["Windchill"],
                 uploaded_at=date(2026, 12, 1), segment=segments[0] if segments else None,
                 segments=segments, **kw)


@pytest.fixture()
def repo(tmp_path):
    r = JsonAssetRepository(str(tmp_path))
    r.replace_source_rows([kit("bobcat-xdp", XDP), kit("creo-only", ["CAD"]),
                           kit("no-segment", [])], "sharepoint")
    return r


def ids(page):
    return sorted(a.id for a in page.items)


def test_the_demo_keeps_every_segment_and_the_first_as_segment(repo):
    asset = repo.get("bobcat-xdp")
    assert asset.segments == XDP
    assert asset.segment == "ALM"


def test_the_filter_finds_it_under_each_of_its_segments(repo):
    for s in XDP:
        assert "bobcat-xdp" in ids(repo.list(AssetQuery(segments=[s])))
    assert ids(repo.list(AssetQuery(segments=["CAD"]))) == ["bobcat-xdp", "creo-only"]
    assert ids(repo.list(AssetQuery(segments=["IoT"]))) == []


def test_the_facet_counts_it_under_each(repo):
    counts = {f.value: f.count for f in repo.facets().segments}
    assert counts == {"ALM": 1, "CAD": 2, "PLM": 1, "SLM": 1}


def test_related_demos_share_any_segment(repo):
    assert "creo-only" in [r.id for r in repo.related("bobcat-xdp")]


def test_the_dashboard_counts_it_under_each_and_says_so(repo):
    seg = next(d for d in content_dashboard.summary(repo, date(2026, 12, 18))["dimensions"]
               if d["key"] == "segment")
    counts = {b["value"]: b["count"] for b in seg["buckets"]}
    assert counts == {"CAD": 2, "ALM": 1, "PLM": 1, "SLM": 1, content_dashboard.NOT_SET: 1}
    assert "each" in seg["note"]


def test_a_row_written_before_segments_existed_still_has_its_one(tmp_path):
    r = JsonAssetRepository(str(tmp_path))
    r.replace_source_rows([kit("old", ["PLM"])], "sharepoint")
    rows = r._load_mirror()
    for row in rows:
        row.pop("segments", None)
    assert Asset(id="x", type=AssetType.LDK, title="x", segment="PLM").segments == ["PLM"]
    from backend.repositories.json_repo import _segments
    assert _segments(rows[0]) == ["PLM"]


def test_segment_decides_when_a_value_laid_over_sets_it_alone():
    """A Consensus override sets `segment`; the list it replaced is not kept."""
    row = {"id": "c1", "source": "consensus", "consensus_uuid": "u1",
           "segment": "PLM", "segments": ["PLM"]}
    (laid,) = consensus_overrides.apply([row], {"u1": {"values": {"segment": "CAD"}}})
    from backend.repositories.json_repo import _segments
    assert _segments(laid) == ["CAD"]
    assert Asset(id="c1", type=AssetType.VIDEO, title="c", segment="CAD",
                 segments=["PLM"]).segments == ["CAD"]


def test_an_edit_on_the_hub_shows_every_segment_at_once():
    assert metadata_edit.hub_values("sharepoint", {"segment": ["CAD", "PLM"]}) \
        == {"segment": "CAD", "segments": ["CAD", "PLM"]}
