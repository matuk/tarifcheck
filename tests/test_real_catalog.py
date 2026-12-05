"""Checks on the real imported catalogue. Skipped unless it has been imported locally.

    python -m tarifcheck.tariff_import --version 1.4c

The expected numbers belong to the pinned release named in EXPECTED; another
release needs its own block.
"""

import json

import pytest
from conftest import REPO_ROOT

from tarifcheck.catalog import RefKind, RuleKind, catalog_path, load_catalog
from tarifcheck.tariff_import import REPORT_FILENAME, load_sources

DATA_DIR = REPO_ROOT / "data" / "tariff"
VERSION = "1.4c"
EXPECTED = {
    "technical_version": "1.4c_260402",
    "positions_by_type": {"B": 6, "H": 1042, "R": 86, "Z": 254},
    "rule_lines": 10703,
    "rules_by_kind": {
        "age": 76,
        "cumulable": 4188,
        "not_cumulable": 4258,
        "only_cumulable": 120,
        "quantity": 1315,
        "sex": 60,
        "side_required": 167,
        "supplement_to": 519,
    },
    "scoped_rules": 177,
    # Service groups that list whole chapters: the group rule is printed only on
    # the positions listed by code (open question A-05).
    "scoped_rules_incomplete": {"LG-201", "LG-202"},
    "needs_interpretation": 53,  # open question A-03
    "parent_mismatches": {"MK.20.0300", "MK.20.0310", "VG.10.0110"},  # open question A-04
}

SOURCE = load_sources(DATA_DIR / "sources.toml")[VERSION]
pytestmark = pytest.mark.skipif(
    not catalog_path(SOURCE.technical_version, DATA_DIR).is_file(),
    reason="real catalogue not imported (not part of the repository, decision D-05)",
)


@pytest.fixture(scope="module")
def catalog():
    return load_catalog(SOURCE.technical_version, DATA_DIR)


@pytest.fixture(scope="module")
def report():
    path = DATA_DIR / SOURCE.technical_version / REPORT_FILENAME
    return json.loads(path.read_text(encoding="utf-8"))


def test_pinned_version_and_checksum(catalog):
    assert SOURCE.technical_version == EXPECTED["technical_version"]
    assert catalog.meta.technical_version == SOURCE.technical_version
    assert catalog.meta.sha256 == SOURCE.sha256
    assert catalog.meta.source_url == SOURCE.url


def test_all_positions_are_imported(catalog, report):
    assert len(catalog.positions) == sum(EXPECTED["positions_by_type"].values()) == 1388
    assert report["positions_by_type"] == EXPECTED["positions_by_type"]
    assert all(position.title and position.chapter for position in catalog.positions)


def test_taxpoints_are_present_except_on_percentage_supplements(catalog):
    without = [p for p in catalog.positions if p.al is None or p.ipl is None]
    assert len(without) == 14
    assert all("%-Zuschlag" in position.title for position in without)


def test_no_rule_line_is_lost_and_every_line_is_classified(catalog, report):
    rules = [rule for position in catalog.positions for rule in position.rules]
    assert len(rules) == report["rule_lines"] == EXPECTED["rule_lines"]
    assert report["rules_by_kind"] == EXPECTED["rules_by_kind"]
    assert not [rule for rule in rules if rule.kind is RuleKind.OTHER]
    assert report["parsed_share"] == 1.0


def test_every_target_resolves_to_positions(catalog, report):
    assert report["dangling_targets"] == []
    assert report["dangling_group_members"] == []
    for position in catalog.positions:
        for rule in position.rules:
            for target in rule.targets:
                assert catalog.resolve(target), f"{rule.id}: {target.ref}"


def test_chapter_and_service_group_rules_are_on_all_member_positions(catalog, report):
    assert report["scoped_rules"] == EXPECTED["scoped_rules"]
    incomplete = {line.split(":")[0] for line in report["scoped_rules_incomplete"]}
    assert incomplete == EXPECTED["scoped_rules_incomplete"]
    for position in catalog.positions:
        for rule in position.rules:
            if rule.scope.kind is not RefKind.POSITION:
                assert position.code in catalog.resolve(rule.scope), rule.id


def test_known_open_questions(report):
    assert sum(report["needs_interpretation"].values()) == EXPECTED["needs_interpretation"]
    assert set(report["parent_mismatches"]) == EXPECTED["parent_mismatches"]
    assert report["malformed_predecessors"] == 0


def test_follow_up_minute_of_the_consultation(catalog):
    """docs/tardoc-rule-model.md: counted per minute, at most 15 per session."""
    position = catalog.get("AA.00.0020")
    assert position.type == "Z"
    assert position.parents == ("AA.00.0010",)
    limits = [rule.limit for rule in position.rules if rule.kind is RuleKind.QUANTITY]
    assert [(limit.op, limit.value, limit.counted, limit.per) for limit in limits] == [
        ("<=", 15, "Mal", "Sitzung")
    ]


def test_general_interpretations_cited_by_the_rules_are_present(catalog):
    assert {"15", "17"} <= set(catalog.general_interpretations)
