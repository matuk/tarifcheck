from pathlib import Path

import pytest
from synthetic_workbook import FIXTURE_PATH, TECHNICAL_VERSION, build_mini_catalog

from tarifcheck.catalog import Catalog, Ref, RefKind, RuleKind, dump_catalog, load_catalog


@pytest.fixture(scope="module")
def catalog() -> Catalog:
    return Catalog.model_validate_json(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_fixture_is_the_import_of_the_synthetic_workbook(tmp_path):
    # If this fails after a deliberate change: python tests/synthetic_workbook.py
    assert FIXTURE_PATH.read_text(encoding="utf-8") == build_mini_catalog(tmp_path)


def test_fixture_contains_only_synthetic_codes(catalog):
    assert all(position.code.startswith("ZZ.") for position in catalog.positions)
    assert "example.invalid" in catalog.meta.source_url


def test_fixture_covers_every_rule_kind(catalog):
    kinds = {rule.kind for position in catalog.positions for rule in position.rules}
    assert kinds == set(RuleKind)


def test_dump_and_load_round_trip(catalog, tmp_path):
    path = tmp_path / TECHNICAL_VERSION / "catalog.json"
    path.parent.mkdir()
    path.write_text(dump_catalog(catalog), encoding="utf-8")
    assert load_catalog(TECHNICAL_VERSION, tmp_path) == catalog


def test_load_missing_catalogue_names_the_import_command(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match=r"tarifcheck\.tariff_import"):
        load_catalog("9.9z_999999", tmp_path)


def test_lookup(catalog):
    assert catalog.get("ZZ.00.0010").title == "Testkonsultation, erste 5 Min."
    assert catalog.get("ZZ.99.9999") is None
    assert catalog.has_code("ZZ.00.0020")
    assert not catalog.has_code("AA.00.0010")


def test_resolve_references(catalog):
    assert catalog.resolve(Ref(kind=RefKind.POSITION, ref="ZZ.00.0010")) == {"ZZ.00.0010"}
    assert catalog.resolve(Ref(kind=RefKind.POSITION, ref="ZZ.99.9999")) == frozenset()
    assert catalog.resolve(Ref(kind=RefKind.CHAPTER, ref="ZZ.00")) == {
        "ZZ.00.0010",
        "ZZ.00.0020",
        "ZZ.00.0030",
    }
    assert len(catalog.resolve(Ref(kind=RefKind.CHAPTER, ref="ZZ"))) == len(catalog.positions)
    assert catalog.resolve(Ref(kind=RefKind.SERVICE_GROUP, ref="LG-901")) == {
        "ZZ.10.0010",
        "ZZ.20.0010",
    }
    assert catalog.resolve(Ref(kind=RefKind.SERVICE_GROUP, ref="LG-999")) == frozenset()


def test_target_codes_expand_chapters_and_service_groups(catalog):
    rules = {rule.id: rule for position in catalog.positions for rule in position.rules}
    # "Kumulierbar mit LG-901 Positionen, kumulierbar mit ... aus den Kapiteln [ZZ.00]"
    assert catalog.target_codes(rules["ZZ.10.0020/2"]) == {
        "ZZ.10.0010",
        "ZZ.20.0010",
        "ZZ.00.0010",
        "ZZ.00.0020",
        "ZZ.00.0030",
    }
    assert catalog.target_codes(rules["ZZ.00.0010/1"]) == frozenset()  # quantity rule


def test_every_rule_names_its_source(catalog):
    for position in catalog.positions:
        for number, rule in enumerate(position.rules, start=1):
            assert rule.id == f"{position.code}/{number}"
            assert rule.source.code == position.code
            assert rule.source.line == number
            assert rule.source.sheet == "Tarifpositionen"
            assert rule.source.column == "Regeln bezogen auf die Tarifmechanik"
            assert rule.raw
