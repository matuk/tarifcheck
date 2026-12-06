import json

import pytest
from conftest import REPO_ROOT
from pydantic import ValidationError

from tarifcheck.cases import Case, PatientAge, Side, load_cases
from tarifcheck.findings import FindingType

CASES_DIR = REPO_ROOT / "data" / "cases"
MINIMAL = {
    "id": "T-1",
    "focus": "Test",
    "patient": {"sex": "female", "age": {"years": 40}},
    "documentation": "Synthetischer Testfall.",
    "services": [{"code": "ZZ.00.0010"}, {"code": "ZZ.10.0010", "quantity": 2, "side": "L"}],
}


def test_case_defaults():
    case = Case.model_validate(MINIMAL)
    assert case.services[0].quantity == 1 and case.services[0].side is None
    assert case.services[1].side is Side.LEFT
    assert case.patient.age.in_days == 40 * 360


def test_age_is_compared_in_days_with_30_day_months():
    # Open question A-07.
    assert PatientAge(months=1, days=10).in_days == 40
    assert PatientAge(years=16, days=12).in_days == 16 * 12 * 30 + 12


@pytest.mark.parametrize(
    "change",
    [
        {"patient": {"sex": "female", "age": {"years": 40}, "birth_date": "1986-01-01"}},
        {"patient": {"sex": "unknown", "age": {"years": 40}}},
        {"patient": {"sex": "female", "age": {"months": 12}}},
        {"services": [{"code": "ZZ.00.0010", "quantity": 0}]},
        {"services": [{"code": "ZZ.00.0010", "side": "both"}]},
        {"name": "Muster"},
    ],
)
def test_invalid_cases_are_rejected(change):
    # No field for a date of birth or a name exists (decision D-14).
    with pytest.raises(ValidationError):
        Case.model_validate(MINIMAL | change)


def test_load_cases_orders_by_id_and_checks_the_file_name(tmp_path):
    for case_id in ("B-2", "A-1"):
        (tmp_path / f"{case_id}.json").write_text(json.dumps(MINIMAL | {"id": case_id}))
    assert [case.id for case in load_cases(tmp_path)] == ["A-1", "B-2"]
    (tmp_path / "C-3.json").write_text(json.dumps(MINIMAL | {"id": "other"}))
    with pytest.raises(ValueError, match="differs from the file name"):
        load_cases(tmp_path)


# --- the synthetic cases of the repository ----------------------------------------------


def test_repository_cases_load_and_name_known_finding_types():
    cases = load_cases(CASES_DIR)
    assert len(cases) >= 34
    known = {kind.value for kind in FindingType}
    for case in cases:
        assert set(case.rule_types) <= known, case.id
        assert case.focus and case.documentation and case.services, case.id


def test_repository_cases_use_swiss_spelling():
    for path in CASES_DIR.glob("*.json"):
        assert "ß" not in path.read_text(encoding="utf-8"), path.name


def test_every_repository_case_names_its_difficulty():
    """intents/INT-03.md: every case has a clear difficulty."""
    cases = load_cases(CASES_DIR)
    assert len(cases) >= 30
    assert not [case.id for case in cases if not case.difficulty]
    assert not [case.id for case in cases if len(set(case.difficulty)) != len(case.difficulty)]
