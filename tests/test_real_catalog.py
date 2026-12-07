"""Checks on the real imported catalogue. Skipped unless it has been imported locally.

    python -m tarifcheck.tariff_import --version 1.4c

The expected numbers belong to the pinned release named in EXPECTED; another
release needs its own block.
"""

import json

import pytest
from conftest import REPO_ROOT

from tarifcheck.cases import load_cases
from tarifcheck.catalog import RefKind, RuleKind, catalog_path, load_catalog, load_flat_rates
from tarifcheck.rules import check_case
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
    assert {"6", "15", "16", "17"} <= set(catalog.general_interpretations)


# --- flat rates and rule check (INT-02) -------------------------------------------------


@pytest.fixture(scope="module")
def flat_rates():
    return load_flat_rates(SOURCE.technical_version, DATA_DIR)


def test_flat_rates_are_imported_and_distinct_from_tardoc(catalog, flat_rates, report):
    assert len(flat_rates.flat_rates) == report["flat_rates"] == 314
    assert flat_rates.meta.version == report["flat_rate_version"] == "v1.1c"
    assert not [fr.code for fr in flat_rates.flat_rates if catalog.has_code(fr.code)]


def test_assumption_a01_reference_services_with_their_own_list(catalog):
    """docs/open_questions.md, A-01: the numbers that led to the narrower assumption."""
    permissions = (RuleKind.CUMULABLE, RuleKind.ONLY_CUMULABLE)
    with_list = [
        p
        for p in catalog.positions
        if p.type == "Z" and any(r.kind in permissions for r in p.rules)
    ]
    without_own_main = [
        p
        for p in with_list
        if not set(p.parents)
        <= {code for r in p.rules if r.kind in permissions for code in catalog.target_codes(r)}
    ]
    assert (len(with_list), len(without_own_main)) == (163, 157)
    own_list = [
        p
        for p in catalog.positions
        if p.type == "R"
        and any(r.kind is RuleKind.CUMULABLE and r.scope.kind is RefKind.POSITION for r in p.rules)
    ]
    assert len(own_list) == 52


def test_rule_check_runs_on_every_repository_case(catalog, flat_rates):
    cases = load_cases(REPO_ROOT / "data" / "cases")
    for case in cases:
        findings = check_case(case, catalog, flat_rates)
        assert {finding.type.value for finding in findings} <= set(case.rule_types), case.id
        for finding in findings:
            assert finding.rule_id and finding.sources, case.id
            assert finding.catalog_version == EXPECTED["technical_version"]


def test_no_position_excludes_itself(catalog):
    """A position on its own never excludes itself (8 chapter rules name their own chapter)."""
    from tarifcheck.cases import Case
    from tarifcheck.findings import FindingType

    for position in catalog.positions:
        case = Case.model_validate(
            {
                "id": "single",
                "focus": "Einzelposition",
                "patient": {"sex": "female", "age": {"years": 40}},
                "documentation": "Synthetischer Testfall.",
                "services": [{"code": position.code, "side": "L"}],
            }
        )
        kinds = {finding.type for finding in check_case(case, catalog)}
        assert not kinds & {FindingType.NOT_CUMULABLE, FindingType.ONLY_CUMULABLE}, position.code
        assert FindingType.UNKNOWN_CODE not in kinds


# --- documentation check (INT-01) -----------------------------------------------------------


def test_catalogue_block_lists_every_position_once(catalog):
    from tarifcheck.claude_checker import catalog_block

    lines = catalog_block(catalog).splitlines()[2:-1]
    assert len(lines) == len({line.split("\t")[0] for line in lines}) == 1388
    assert all(len(line.split("\t")) == 3 for line in lines)


def test_split_cases_have_only_the_labelled_rule_findings_and_gold_codes_exist(catalog, flat_rates):
    """Documentation cases are clean for the rule check, except the labelled mixed cases."""
    from tarifcheck.evaluate import load_gold, load_split
    from tarifcheck.findings import DOC_FINDING_TYPES

    gold = load_gold(REPO_ROOT / "evals")
    cases = {case.id: case for case in load_cases(REPO_ROOT / "data" / "cases")}
    in_splits = [
        case_id
        for name in ("dev", "test")
        for case_id in load_split(name, REPO_ROOT / "evals" / "splits.json")
    ]
    assert len(in_splits) == len(set(in_splits)) and set(in_splits) <= set(cases)
    for case_id in in_splits:
        if case_id not in gold.cases:
            continue  # proposed, not yet labelled by a human; the eval refuses such a case
        case = cases[case_id]
        expected_rules = {(e.type, e.code) for e in gold.cases[case_id]} - {
            (e.type, e.code) for e in gold.cases[case_id] if e.type in DOC_FINDING_TYPES
        }
        found = {(f.type, f.code) for f in check_case(case, catalog, flat_rates)}
        assert found == expected_rules, case_id
        billed = {item.code for item in case.services}
        for expected in gold.cases[case_id]:
            if expected.type in DOC_FINDING_TYPES:
                assert catalog.has_code(expected.code)
                assert (expected.code in billed) == (expected.type.value != "MISSING"), case_id


# --- review app (INT-04) ----------------------------------------------------------------


def test_sample_queue_holds_the_current_rule_findings(catalog, flat_rates):
    """The committed sample must not drift from the rule check or the catalogue version."""
    from tarifcheck.review import SAMPLE_QUEUE_PATH, load_queue

    queue = load_queue(REPO_ROOT / SAMPLE_QUEUE_PATH)
    cases = {case.id: case for case in load_cases(REPO_ROOT / "data" / "cases")}
    for entry in queue.entries:
        expected = tuple(check_case(cases[entry.case_id], catalog, flat_rates))
        assert entry.rule_findings == expected, entry.case_id
        assert entry.catalog_version == EXPECTED["technical_version"]
        assert all(catalog.has_code(finding.code) for finding in entry.doc_findings)


# --- SAP-style mock (INT-05) ------------------------------------------------------------


def test_all_repository_cases_and_their_rule_findings_are_the_same_through_the_mock(
    catalog, flat_rates
):
    pytest.importorskip("mcp")
    from tarifcheck.sources import SapMockSource, check_tariff_version

    source = SapMockSource(REPO_ROOT / "data" / "cases", DATA_DIR)
    from_mock = source.load_all()
    from_files = load_cases(REPO_ROOT / "data" / "cases")
    assert len(from_mock) == len(from_files) >= 82
    check_tariff_version(source, EXPECTED["technical_version"])
    for mock_case, file_case in zip(from_mock, from_files, strict=True):
        neutral = {"difficulty": (), "rule_types": (), "focus": mock_case.focus}
        assert mock_case == file_case.model_copy(update=neutral)
        assert file_case.focus not in mock_case.focus  # the mock does not leak the expected finding
        assert check_case(mock_case, catalog, flat_rates) == check_case(
            file_case, catalog, flat_rates
        )
