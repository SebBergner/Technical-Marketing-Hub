"""Demo kits tagged with products PTC's term set lacks (2026-12-01).

Scott could not tag his Jetstream LDK and VDK: the Demo Catalog's Product
column is managed metadata, the term set has no Jetstream, and the app
cannot add terms. Liwei added "Hub Products" (HubProducts), a multi-choice
column, to the Demo Catalog holding the 11 Hub products no term's family
covers. The form offers terms and those together; a term is written to
Product, anything else to HubProducts; the sync reads both.
"""
from __future__ import annotations

import pytest

from backend.integrations.graph import migration_writer as w
from backend.integrations.graph import upload_writer as uw
from backend.integrations.graph.sync import build_assets
from backend.services import metadata_edit as me
from backend.services import upload_targets as ut
from tests.test_graph import folder

TERMS = w.TermIndex({"creo parametric": ("Creo Parametric", "g-1"),
                     "windchill pdmlink": ("Windchill PDMLink", "g-2")})
EXTRAS = ("PTC Jetstream", "PTC Orbit")


def kit_target(extras=EXTRAS, has=True) -> uw.Target:
    return uw.Target(spec=ut.TARGETS["demo_catalog"], site_id="s", drive_id="d", list_id="l",
                     demo_content_type_id="0x0120", product_note_field="Product_0",
                     choices={"products": sorted([*TERMS.labels(), *extras])}, terms=TERMS,
                     has_product_extras=has, product_extras=tuple(extras))


# ───────────────────────────────────────────────────────── the form's options
class FakeGraph:
    """Just what resolve() reads: the library, its columns and content types."""

    def __init__(self, with_column=True):
        choice = lambda *c: {"choices": list(c)}               # noqa: E731
        self.columns = [
            {"name": "Product_0", "displayName": "Product_0"},
            {"name": "Demo_x0020_Type", "choice": choice("Live Demo Kit", "Virtual Demo Kit")},
            {"name": "DocumentSetDescription"}, {"name": "Segment", "choice": choice("CAD")},
            {"name": "Customer_x0020_Facing"}, {"name": "Contains_x0020_Audio"},
            {"name": "Product_x0020_Version"}, {"name": "Language", "choice": choice("English")},
            {"name": "Owned_x0020_By", "choice": choice("TDD")},
            {"name": "OriginalPublishDate"}, {"name": ut.PREVIEW_COLUMN}]
        if with_column:
            # One option that is also a term: offered once, stored as the term.
            self.columns.append({"name": "HubProducts",
                                 "choice": choice("PTC Jetstream", "PTC Orbit", "Creo Parametric")})

    def resolve_site(self):
        return type("Site", (), {"site_id": "site"})()

    def find_drive(self, site_id, library):
        return type("Drive", (), {"drive_id": "drive"})()

    def _request(self, method, url, params=None, **kw):
        if url.endswith("/list"):
            return {"id": "list"}
        if url.endswith("/contentTypes"):
            return {"value": [{"name": "Demo", "id": "0x0120D5", "documentSet": {"shared": []}}]}
        raise AssertionError(url)

    def _paged(self, url, params):
        assert url.endswith("/columns"), url
        return iter(self.columns)


@pytest.fixture
def terms_known(monkeypatch):
    monkeypatch.setattr(w.TermIndex, "load", classmethod(lambda cls, *a, **k: TERMS))
    uw._cache.clear()
    yield
    uw._cache.clear()


def test_the_form_offers_the_terms_and_the_products_no_term_names(terms_known):
    target = uw.resolve(FakeGraph(), ut.TARGETS["demo_catalog"], fresh=True)
    assert target.choices["products"] == ["Creo Parametric", "PTC Jetstream", "PTC Orbit",
                                          "Windchill PDMLink"]
    assert target.has_product_extras and target.product_extras == ("PTC Jetstream", "PTC Orbit")


def test_a_demo_catalog_without_the_column_still_offers_its_terms(terms_known):
    target = uw.resolve(FakeGraph(with_column=False), ut.TARGETS["demo_catalog"], fresh=True)
    assert target.choices["products"] == ["Creo Parametric", "Windchill PDMLink"]
    assert not target.has_product_extras


# ─────────────────────────────────────────────────────────────── writing
def test_a_term_goes_to_product_and_the_rest_to_hub_products():
    fields, note = uw.metadata_fields(kit_target(), ut.TARGETS["demo_catalog"].kinds[0],
                                      {"products": ["Creo Parametric", "PTC Jetstream"]})
    assert fields["HubProducts"] == ["PTC Jetstream"]
    assert fields["HubProducts@odata.type"] == "Collection(Edm.String)"
    assert note == {"Product_0": "Creo Parametric|g-1"}
    assert uw.unknown_products(kit_target(), ["Creo Parametric", "PTC Jetstream"]) == []
    assert uw.unknown_products(kit_target(), ["Onshape"]) == ["Onshape"]


def test_jetstream_alone_writes_no_empty_term_note():
    fields, note = uw.metadata_fields(kit_target(), ut.TARGETS["demo_catalog"].kinds[0],
                                      {"products": ["PTC Jetstream"]})
    assert fields["HubProducts"] == ["PTC Jetstream"] and note == {}


def test_without_the_column_nothing_is_written_to_it():
    fields, note = uw.metadata_fields(kit_target(extras=(), has=False),
                                      ut.TARGETS["demo_catalog"].kinds[0],
                                      {"products": ["Creo Parametric"]})
    assert "HubProducts" not in fields and note == {"Product_0": "Creo Parametric|g-1"}


def test_demo_video_still_writes_every_product_to_hub_products():
    spec = ut.TARGETS["demo_video"]
    target = uw.Target(spec=spec, site_id="s", drive_id="d", list_id="l",
                       demo_content_type_id="0x0120", product_note_field=None)
    fields, note = uw.metadata_fields(target, spec.kinds[0], {"products": ["Creo", "Windchill"]})
    assert fields["HubProducts"] == ["Creo", "Windchill"] and note == {}


# ─────────────────────────────────────────────────────────────── editing
FOLDER = {"Product": [{"Label": "Creo Parametric", "TermGuid": "g-1"}],
          "HubProducts": ["PTC Jetstream"]}


def test_the_editor_shows_both_columns_as_one_list():
    values = me.values_of(ut.TARGETS["demo_catalog"], FOLDER)
    assert values["products"] == ["Creo Parametric", "PTC Jetstream"]


def test_jetstream_may_be_added_to_or_removed_from_a_kit():
    spec, target = ut.TARGETS["demo_catalog"], kit_target()
    current = me.values_of(spec, FOLDER)
    out = me.changes(spec, target, {"products": ["Creo Parametric", "PTC Jetstream",
                                                 "PTC Orbit"]}, current)
    assert out == {"products": ["Creo Parametric", "PTC Jetstream", "PTC Orbit"]}
    out = me.changes(spec, target, {"products": ["Creo Parametric"]}, current)
    fields, note = uw.metadata_fields(target, spec.kinds[0], out)
    assert fields["HubProducts"] == [], "the choice column clears"
    assert note == {"Product_0": "Creo Parametric|g-1"}


def test_a_kit_with_jetstream_only_may_drop_it():
    spec, target = ut.TARGETS["demo_catalog"], kit_target()
    current = me.values_of(spec, {"HubProducts": ["PTC Jetstream"]})
    assert me.changes(spec, target, {"products": []}, current) == {"products": []}


def test_the_last_term_is_still_cleared_in_sharepoint_only():
    spec, target = ut.TARGETS["demo_catalog"], kit_target()
    current = me.values_of(spec, FOLDER)
    with pytest.raises(ut.UploadInvalid, match="Creo Parametric.*clear them in SharePoint"):
        me.changes(spec, target, {"products": ["PTC Jetstream"]}, current)


# ─────────────────────────────────────────────────────────────── the sync
def test_the_sync_reads_the_terms_and_hub_products_together():
    items = [folder("PTC Jetstream VDK", demo_type="Virtual Demo Kit",
                    Product=None, HubProducts=["PTC Jetstream"]),
             folder("Creo And Jetstream LDK", HubProducts=["PTC Jetstream"]),
             folder("Plain Creo LDK")]
    assets = {a.title: a for a in build_assets(items)[0]}
    assert assets["PTC Jetstream VDK"].products == ["PTC Jetstream"]
    assert assets["Creo And Jetstream LDK"].products == ["Creo Parametric", "PTC Jetstream"]
    assert assets["Plain Creo LDK"].products == ["Creo Parametric"]
