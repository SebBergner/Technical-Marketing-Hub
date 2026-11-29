"""Facets tell the page which umbrella each product family rolls into
(2026-11-29), so a link filtered by product (/?family=Mathcad) can light
that umbrella in Browse by Product. The mapping is taxonomy.py's."""
from __future__ import annotations

import json

from backend.repositories.json_repo import JsonAssetRepository
from backend.services import taxonomy


def _repo(tmp_path, products_per_asset):
    (tmp_path / "mirror").mkdir()
    (tmp_path / "owned").mkdir()
    rows = [{"id": f"a{i}", "type": "video", "title": f"Demo {i}", "products": products}
            for i, products in enumerate(products_per_asset)]
    (tmp_path / "mirror" / "sharepoint.json").write_text(json.dumps(rows), encoding="utf-8")
    return JsonAssetRepository(str(tmp_path))


def test_each_family_names_the_umbrella_it_rolls_into(tmp_path):
    repo = _repo(tmp_path, [["Creo"], ["Mathcad"], ["Arbortext"], ["Windchill"],
                            ["ProENGINEER Wildfire"]])
    facets = repo.facets()
    families = {f.value for f in facets.product_families}
    assert facets.family_umbrellas == {
        f: taxonomy.umbrella_of(f) for f in families if taxonomy.umbrella_of(f)}
    assert facets.family_umbrellas["Creo"] == "Creo"
    assert facets.family_umbrellas["Mathcad"] == "Creo"
    assert facets.family_umbrellas["Arbortext"] == "Windchill"
    # No umbrella, no entry: the sidebar has nothing to light for it.
    assert "ProENGINEER Wildfire" in families
    assert "ProENGINEER Wildfire" not in facets.family_umbrellas


def test_every_umbrella_named_is_one_the_sidebar_lists(tmp_path):
    repo = _repo(tmp_path, [["Creo"], ["Mathcad"], ["Codebeamer"], ["PTC Modeler"]])
    facets = repo.facets()
    umbrellas = {f.value for f in facets.umbrella_families}
    assert set(facets.family_umbrellas.values()) <= umbrellas


def test_the_taxonomy_api_sends_the_mapping(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app import app
    from backend.config import settings
    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    _repo(tmp_path, [["Creo"], ["Mathcad"]])
    body = TestClient(app, base_url="http://localhost").get("/api/taxonomy").json()
    assert body["family_umbrellas"] == {"Creo": "Creo", "Mathcad": "Creo"}
