"""Keyword baseline against the synthetic catalogue (chapter ZZ)."""

import pytest
from synthetic_workbook import FIXTURE_PATH

from tarifcheck.baseline import BASELINE_NAME, check_case_with_baseline, keywords
from tarifcheck.cases import Case
from tarifcheck.catalog import Catalog

CONSULTATION, MINUTE, SERIES, PLAIN = "ZZ.00.0010", "ZZ.00.0020", "ZZ.40.0010", "ZZ.20.0020"


@pytest.fixture(scope="module")
def catalog() -> Catalog:
    return Catalog.model_validate_json(FIXTURE_PATH.read_text(encoding="utf-8"))


def check(catalog, documentation, *services):
    case = Case.model_validate(
        {
            "id": "B-1",
            "focus": "Test",
            "patient": {"sex": "female", "age": {"years": 40}},
            "documentation": documentation,
            "services": [{"code": code, "quantity": quantity} for code, quantity in services],
        }
    )
    result = check_case_with_baseline(case, catalog)
    return {finding.key: finding for finding in result.findings}, result.drops


def test_keywords_drop_tariff_wording_and_keep_abbreviations():
    assert keywords("Testkonsultation, erste 5 Min.") == ("testkonsultation",)
    assert keywords("+ Röntgen Knie, jede weitere Aufnahme, pro Seite") == ("röntgen", "knie")
    assert keywords("Elektrokardiogramm (EKG)") == ("elektrokardiogramm", "ekg")
    assert keywords("MR Thorax") == ("mr", "thorax")


def test_documented_and_billed_service_gives_no_finding(catalog):
    findings, drops = check(catalog, "Eine Testserie wurde durchgeführt.", (SERIES, 1))
    assert findings == {} and not drops


def test_missing_needs_every_keyword_of_a_main_service(catalog):
    findings, _ = check(catalog, "Eine Testserie und eine Testleistung.", (CONSULTATION, 1))
    assert ("MISSING", SERIES) in findings
    assert findings[("MISSING", SERIES)].quote == "Testserie"
    assert findings[("MISSING", SERIES)].model == BASELINE_NAME
    assert ("MISSING", PLAIN) not in findings  # "Regeln" does not occur
    assert ("MISSING", "ZZ.40.0030") not in findings  # reference services are never proposed


def test_unsupported_when_no_keyword_occurs(catalog):
    findings, _ = check(catalog, "Nur ein Gespräch.", (SERIES, 1))
    unsupported = findings[("UNSUPPORTED", SERIES)]
    assert unsupported.evidence == "not_documented" and unsupported.quote is None


def test_inflected_and_compound_words_match_by_prefix(catalog):
    findings, _ = check(catalog, "Zwei Testserien wurden durchgeführt.", (SERIES, 1))
    assert findings == {}


def test_baseline_does_not_understand_negation(catalog):
    """The weakness the comparison is about: a waived service counts as documented."""
    findings, _ = check(catalog, "Auf die Testserie wurde verzichtet.", (SERIES, 1))
    assert findings == {}
    findings, _ = check(catalog, "Auf die Testserie wurde verzichtet.", (CONSULTATION, 1))
    assert ("MISSING", SERIES) in findings


def test_quantity_of_a_per_minute_supplement_subtracts_the_first_minutes(catalog):
    documentation = "Dauer der Testkonsultation 12 Minuten."
    findings, _ = check(catalog, documentation, (CONSULTATION, 1), (MINUTE, 5))
    quantity = findings[("QUANTITY", MINUTE)]
    assert (quantity.billed_quantity, quantity.documented_quantity) == (5, 7)
    assert quantity.quote == "12 Minuten"
    findings, drops = check(catalog, documentation, (CONSULTATION, 1), (MINUTE, 7))
    assert findings == {} and drops == {"quantity_not_different": 1}


def test_quantity_needs_minutes_in_the_sentence_that_names_the_service(catalog):
    documentation = "Testkonsultation. Der Verband dauerte 12 Minuten."
    findings, _ = check(catalog, documentation, (CONSULTATION, 1), (MINUTE, 5))
    assert findings == {}


def test_codes_outside_the_catalogue_are_ignored(catalog):
    findings, drops = check(catalog, "Nur ein Gespräch.", ("Z98.01A", 1))
    assert findings == {} and not drops
