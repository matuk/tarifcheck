"""Rule check against the synthetic catalogue (chapter ZZ, see tests/synthetic_workbook.py)."""

import pytest
from synthetic_workbook import FIXTURE_PATH, build_flat_rate_workbook, synthetic_flat_rate_source

from tarifcheck.cases import Case
from tarifcheck.catalog import Catalog
from tarifcheck.findings import FindingType as T
from tarifcheck.rules import (
    ANNEX_B_FLAT_RATE,
    RULE_SIDE_IN_TITLE,
    RULE_UNKNOWN_CODE,
    RuleSettings,
    check_case,
)
from tarifcheck.tariff_import import build_flat_rates

CONSULTATION, MINUTE, VISIT = "ZZ.00.0010", "ZZ.00.0020", "ZZ.00.0030"
PROCEDURE, REFERENCE = "ZZ.10.0010", "ZZ.10.0020"  # per side, female, from 16 years
PERCENTAGE, PLAIN, SIDE_TITLE = "ZZ.20.0010", "ZZ.20.0020", "ZZ.20.0030"
BOY_EXAM, EXAM_NO_GROUP, EXAM_OWN_BAN = "ZZ.30.0010", "ZZ.30.0020", "ZZ.30.0030"
SERIES, PER_SERIES, REPORTING, TWO_MAINS = "ZZ.40.0010", "ZZ.40.0020", "ZZ.40.0030", "ZZ.40.0040"
EXCLUDED_A, EXCLUDED_B = "ZZ.50.0010", "ZZ.50.0020"
FLAT_RATE = "Z98.01A"


@pytest.fixture(scope="module")
def catalog() -> Catalog:
    return Catalog.model_validate_json(FIXTURE_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def flat_rates(tmp_path_factory):
    path = build_flat_rate_workbook(tmp_path_factory.mktemp("flat") / "flat_rates.xlsx")
    return build_flat_rates(path, synthetic_flat_rate_source())


def case(*services, sex="female", age=(30, 0, 0)) -> Case:
    """Services as code, (code, quantity) or (code, quantity, side)."""
    items = []
    for service in services:
        code, quantity, side = (
            (service, 1, None) if isinstance(service, str) else (*service, None)[:3]
        )
        items.append({"code": code, "quantity": quantity, "side": side})
    years, months, days = age
    return Case.model_validate(
        {
            "id": "T-1",
            "focus": "Test",
            "patient": {"sex": sex, "age": {"years": years, "months": months, "days": days}},
            "documentation": "Synthetischer Testfall.",
            "services": items,
        }
    )


def keys(findings) -> list[tuple[T, str]]:
    return [(finding.type, finding.code) for finding in findings]


def only(findings, kind: T):
    (finding,) = [finding for finding in findings if finding.type is kind]
    return finding


# --- clean cases ------------------------------------------------------------------------


def test_clean_cases_have_no_findings(catalog):
    assert check_case(case(CONSULTATION, (MINUTE, 15)), catalog) == []
    assert check_case(case((PROCEDURE, 1, "L"), (PROCEDURE, 1, "R"), REFERENCE), catalog) == []
    assert check_case(case(PLAIN, (SERIES, 3), (PER_SERIES, 6)), catalog) == []


def test_every_finding_names_rule_source_and_catalogue_version(catalog):
    findings = check_case(
        case(CONSULTATION, (MINUTE, 16), VISIT, PROCEDURE, "ZZ.99.9999", sex="male"), catalog
    )
    assert len(findings) >= 5
    for finding in findings:
        assert finding.rule_id and finding.sources and finding.message
        assert finding.catalog_version == catalog.meta.technical_version
        assert finding.case_id == "T-1"


def test_at_most_one_finding_per_type_and_code_and_sorted(catalog):
    findings = check_case(case(VISIT, CONSULTATION, (MINUTE, 16), (CONSULTATION, 1)), catalog)
    assert keys(findings) == sorted(set(keys(findings)), key=lambda key: (key[1], key[0].value))


# --- unknown codes and flat rates -------------------------------------------------------


def test_unknown_code(catalog, flat_rates):
    findings = check_case(case(CONSULTATION, "ZZ.99.9999"), catalog, flat_rates)
    assert keys(findings) == [(T.UNKNOWN_CODE, "ZZ.99.9999")]
    assert findings[0].rule_id == RULE_UNKNOWN_CODE
    assert catalog.meta.technical_version in findings[0].sources[0]


def test_flat_rate_with_single_services(catalog, flat_rates):
    findings = check_case(case(FLAT_RATE, CONSULTATION, MINUTE), catalog, flat_rates)
    assert keys(findings) == [(T.FLAT_RATE_MIX, FLAT_RATE)]
    assert findings[0].related_codes == (CONSULTATION, MINUTE)
    assert findings[0].sources == (ANNEX_B_FLAT_RATE,)


def test_flat_rate_alone_is_fine(catalog, flat_rates):
    assert check_case(case(FLAT_RATE), catalog, flat_rates) == []


def test_flat_rate_with_only_an_unknown_code_is_not_a_mix(catalog, flat_rates):
    findings = check_case(case(FLAT_RATE, "ZZ.99.9999"), catalog, flat_rates)
    assert keys(findings) == [(T.UNKNOWN_CODE, "ZZ.99.9999")]


def test_flat_rate_code_is_unknown_without_a_flat_rate_catalogue(catalog):
    assert keys(check_case(case(FLAT_RATE), catalog)) == [(T.UNKNOWN_CODE, FLAT_RATE)]


# --- quantities -------------------------------------------------------------------------


def test_quantity_per_session(catalog):
    findings = check_case(case(CONSULTATION, (MINUTE, 16)), catalog)
    assert keys(findings) == [(T.QUANTITY_SESSION, MINUTE)]
    assert findings[0].rule_id == f"{MINUTE}/1"
    assert findings[0].rule_text == "<= 15 Mal pro Sitzung"
    assert "GI-15" in findings[0].sources


def test_quantity_is_summed_over_items(catalog):
    findings = check_case(case(CONSULTATION, CONSULTATION), catalog)
    assert keys(findings) == [(T.QUANTITY_SESSION, CONSULTATION)]


def test_quantity_per_side(catalog):
    assert keys(check_case(case((PROCEDURE, 2, "L")), catalog)) == [(T.QUANTITY_SIDE, PROCEDURE)]
    assert keys(check_case(case((PROCEDURE, 1, "L"), (PROCEDURE, 1, "L")), catalog)) == [
        (T.QUANTITY_SIDE, PROCEDURE)
    ]
    assert check_case(case((PROCEDURE, 1, "L"), (PROCEDURE, 1, "R")), catalog) == []


def test_limit_per_time_window_is_not_applied(catalog):
    # "<= 2 Mal pro 90 Tage" needs the case history, which the demo does not have.
    rule = next(r for r in catalog.get(PROCEDURE).rules if r.raw == "<= 2 Mal pro 90 Tage")
    assert not rule.in_demo
    assert check_case(case((PROCEDURE, 1, "L"), (PROCEDURE, 1, "R")), catalog) == []


def test_quantity_per_main_service(catalog):
    findings = check_case(case(SERIES, (PER_SERIES, 3)), catalog)
    assert keys(findings) == [(T.QUANTITY_MAIN_SERVICE, PER_SERIES)]
    assert findings[0].related_codes == (SERIES,)
    assert check_case(case(SERIES, (PER_SERIES, 2)), catalog) == []
    assert check_case(case((SERIES, 2), (PER_SERIES, 4)), catalog) == []


def test_quantity_per_main_service_without_main_service_is_one_finding(catalog):
    assert keys(check_case(case((PER_SERIES, 5)), catalog)) == [
        (T.SUPPLEMENT_WITHOUT_MAIN, PER_SERIES)
    ]


def test_per_main_service_on_a_reference_service_is_not_applied(catalog):
    # Open question A-06: the catalogue names no main service for it.
    assert check_case(case(SERIES, (REPORTING, 5)), catalog) == []


# --- side -------------------------------------------------------------------------------


def test_missing_side(catalog):
    findings = check_case(case(PROCEDURE), catalog)
    assert keys(findings) == [(T.SIDE_MISSING, PROCEDURE)]
    assert findings[0].rule_id == f"{PROCEDURE}/2"
    assert "GI-17" in findings[0].sources


def test_missing_side_on_one_of_two_items(catalog):
    findings = check_case(case((PROCEDURE, 1, "L"), PROCEDURE), catalog)
    assert keys(findings) == [(T.SIDE_MISSING, PROCEDURE)]


def test_side_required_by_the_title_alone(catalog):
    findings = check_case(case(SIDE_TITLE), catalog)
    assert keys(findings) == [(T.SIDE_MISSING, SIDE_TITLE)]
    assert findings[0].rule_id == RULE_SIDE_IN_TITLE
    assert findings[0].sources[0] == "GI-17"
    assert check_case(case((SIDE_TITLE, 1, "R")), catalog) == []


# --- supplements and reference services -------------------------------------------------


def test_supplement_without_main_service(catalog):
    findings = check_case(case((MINUTE, 5), PLAIN), catalog)
    assert keys(findings) == [(T.SUPPLEMENT_WITHOUT_MAIN, MINUTE)]
    assert findings[0].rule_id == f"{MINUTE}/2"
    assert "GI-06" in findings[0].sources


def test_parent_column_counts_as_main_service(catalog):
    services = case(TWO_MAINS, (PROCEDURE, 1, "L"))
    assert check_case(services, catalog) == []
    strict = RuleSettings(parent_column_counts=False)  # A-04 switched off
    assert keys(check_case(services, catalog, settings=strict)) == [
        (T.SUPPLEMENT_WITHOUT_MAIN, TWO_MAINS)
    ]


def test_reference_service_without_a_listed_service(catalog):
    finding = only(check_case(case(REFERENCE), catalog), T.REFERENCE_MISSING)
    assert finding.code == REFERENCE
    assert finding.assumptions == ("A-01", "A-03")  # its list names several targets
    assert "GI-06" in finding.sources


def test_reference_service_with_a_listed_service(catalog):
    assert check_case(case(REFERENCE, (PROCEDURE, 1, "R")), catalog) == []
    assert check_case(case(REFERENCE, PERCENTAGE), catalog) == []  # via LG-901


def test_reference_service_without_own_list_is_not_checked(catalog):
    assert check_case(case(REPORTING), catalog) == []


def test_reference_check_can_be_switched_off(catalog):
    settings = RuleSettings(reference_needs_listed_service=False)
    assert check_case(case(REFERENCE), catalog, settings=settings) == []


# --- cumulation -------------------------------------------------------------------------


def test_mutual_exclusion_is_reported_once_on_the_first_code(catalog):
    findings = check_case(case(VISIT, CONSULTATION), catalog)
    assert keys(findings) == [(T.NOT_CUMULABLE, CONSULTATION)]
    assert findings[0].related_codes == (VISIT,)
    assert findings[0].rule_id == f"{CONSULTATION}/2"
    assert findings[0].assumptions == ()
    assert {"GI-15", "GI-16"} <= set(findings[0].sources)


def test_one_sided_exclusion_is_reported_on_the_code_that_carries_the_rule(catalog):
    findings = check_case(case(PLAIN, EXAM_NO_GROUP), catalog)
    assert keys(findings) == [(T.NOT_CUMULABLE, EXAM_NO_GROUP)]
    assert findings[0].related_codes == (PLAIN,)


def test_chapter_rule_applies_to_every_position_of_the_chapter(catalog):
    for code in (CONSULTATION, VISIT):
        findings = check_case(case(code, (PROCEDURE, 1, "L")), catalog)
        assert keys(findings) == [(T.NOT_CUMULABLE, code)]
        assert "Kapitels ZZ.00" in findings[0].rule_text


def test_exclusion_names_the_recorded_supplements(catalog):
    finding = only(check_case(case(CONSULTATION, MINUTE, VISIT), catalog), T.NOT_CUMULABLE)
    assert MINUTE in finding.message and finding.related_codes == (VISIT,)


def test_service_group_permission_lifts_a_chapter_prohibition(catalog):
    # GI-16: the rule of the lowest level applies; a service group ranks below a chapter.
    boy = {"sex": "male", "age": (5, 0, 0)}
    assert check_case(case(BOY_EXAM, PLAIN, **boy), catalog) == []


def test_prohibition_wins_a_tie_with_a_permission(catalog):
    services = case(EXAM_OWN_BAN, PLAIN)
    findings = check_case(services, catalog)
    assert keys(findings) == [(T.NOT_CUMULABLE, EXAM_OWN_BAN)]
    assert findings[0].assumptions == ("A-02",)
    assert findings[0].rule_id == f"{EXAM_OWN_BAN}/1"  # the position rule, not the chapter rule
    lenient = RuleSettings(prohibition_wins_tie=False)
    assert check_case(services, catalog, settings=lenient) == []


def test_a_chapter_that_excludes_itself_does_not_exclude_the_position_itself(catalog):
    assert check_case(case((EXCLUDED_A, 2)), catalog) == []
    findings = check_case(case(EXCLUDED_B, EXCLUDED_A), catalog)
    assert keys(findings) == [(T.NOT_CUMULABLE, EXCLUDED_A)]


def test_only_cumulable_is_exhaustive(catalog):
    findings = check_case(case(REFERENCE, (PROCEDURE, 1, "L"), SERIES), catalog)
    assert keys(findings) == [(T.ONLY_CUMULABLE, REFERENCE)]
    assert findings[0].related_codes == (SERIES,)
    assert findings[0].assumptions == ("A-01", "A-03")
    assert findings[0].rule_id == f"{REFERENCE}/1"


def test_only_cumulable_allows_supplements_of_allowed_services(catalog):
    # GI-15: TWO_MAINS is a supplement of PROCEDURE, which the list allows.
    assert check_case(case(REFERENCE, (PROCEDURE, 1, "L"), TWO_MAINS), catalog) == []


def test_only_cumulable_can_be_switched_off(catalog):
    settings = RuleSettings(only_cumulable_is_exhaustive=False)
    services = case(REFERENCE, (PROCEDURE, 1, "L"), SERIES)
    assert check_case(services, catalog, settings=settings) == []


def test_composite_targets_can_be_left_out(catalog):
    # A-03 off: the line that names LG-901 and chapter ZZ.00 is not applied at all.
    settings = RuleSettings(apply_composite_targets=False)
    findings = check_case(case(REFERENCE, PERCENTAGE), catalog, settings=settings)
    assert keys(findings) == [(T.ONLY_CUMULABLE, REFERENCE)]
    assert findings[0].assumptions == ("A-01",)


def test_rules_of_percentage_supplements_are_not_applied(catalog):
    assert check_case(case(PERCENTAGE, PLAIN), catalog) == []


# --- patient ----------------------------------------------------------------------------


def test_sex(catalog):
    findings = check_case(case((PROCEDURE, 1, "L"), sex="male"), catalog)
    assert keys(findings) == [(T.SEX, PROCEDURE)]
    assert "weiblich" in findings[0].message
    assert keys(check_case(case(BOY_EXAM, sex="female", age=(5, 0, 0)), catalog)) == [
        (T.SEX, BOY_EXAM)
    ]


@pytest.mark.parametrize(
    ("age", "expected"),
    [
        ((16, 0, 0), []),
        ((15, 11, 0), []),  # ">= 16 Jahre (-30 Tage)": 30 days before the limit
        ((15, 10, 29), [(T.AGE, PROCEDURE)]),
        ((3, 0, 0), [(T.AGE, PROCEDURE)]),
    ],
)
def test_minimum_age_with_tolerance(catalog, age, expected):
    assert keys(check_case(case((PROCEDURE, 1, "L"), age=age), catalog)) == expected


@pytest.mark.parametrize(
    ("age", "expected"),
    [
        ((0, 2, 5), []),
        ((7, 0, 0), []),
        ((7, 1, 0), []),  # "<= 7 Jahre (+30 Tage)"
        ((7, 1, 1), [(T.AGE, BOY_EXAM)]),
        ((34, 0, 0), [(T.AGE, BOY_EXAM)]),
    ],
)
def test_maximum_age_with_tolerance(catalog, age, expected):
    findings = check_case(case(BOY_EXAM, sex="male", age=age), catalog)
    assert keys(findings) == expected
    assert all(finding.assumptions == ("A-07",) for finding in findings)
