import pytest

from tarifcheck.cases import Case
from tarifcheck.evaluate import Gold, GoldError, evaluate, load_gold, render_report, write_results
from tarifcheck.findings import Finding
from tarifcheck.findings import FindingType as T

VERSION = "0.0t_000000"
TYPES = (T.QUANTITY_SESSION, T.SIDE_MISSING)


def case(case_id: str, *rule_types: T) -> Case:
    return Case.model_validate(
        {
            "id": case_id,
            "focus": f"Fall {case_id}",
            "rule_types": [kind.value for kind in rule_types],
            "patient": {"sex": "male", "age": {"years": 50}},
            "documentation": "Synthetischer Testfall.",
            "services": [{"code": "ZZ.00.0010"}],
        }
    )


def finding(case_id: str, kind: T, code: str, *assumptions: str) -> Finding:
    return Finding(
        case_id=case_id,
        type=kind,
        code=code,
        rule_id=f"{code}/1",
        sources=("Testquelle",),
        assumptions=assumptions,
        message="Test",
        catalog_version=VERSION,
    )


def gold(**cases) -> Gold:
    labels = {
        case_id.replace("_", "-"): [{"type": kind.value, "code": code} for kind, code in expected]
        for case_id, expected in cases.items()
    }
    return Gold.model_validate({"catalog_version": VERSION, "cases": labels})


def run(cases, labels, findings):
    return evaluate(cases, labels, findings, mode="rules", types=TYPES, catalog_version=VERSION)


CASES = [
    case("C-1", T.QUANTITY_SESSION),
    case("C-2", T.QUANTITY_SESSION),
    case("C-3", T.SIDE_MISSING),
    case("C-4", T.SIDE_MISSING, T.QUANTITY_SESSION),
]
GOLD = gold(
    C_1=[(T.QUANTITY_SESSION, "ZZ.00.0020")],
    C_2=[],
    C_3=[(T.SIDE_MISSING, "ZZ.10.0010")],
    C_4=[],
)
PERFECT = {
    "C-1": [finding("C-1", T.QUANTITY_SESSION, "ZZ.00.0020")],
    "C-3": [finding("C-3", T.SIDE_MISSING, "ZZ.10.0010", "A-01")],
}


def test_perfect_run_passes():
    result = run(CASES, GOLD, PERFECT)
    assert result.passed
    assert result.total.precision == result.total.recall == 1.0
    assert result.by_type["QUANTITY_SESSION"].positive_cases == 1
    assert result.by_type["QUANTITY_SESSION"].negative_cases == 2  # C-2 and C-4
    assert result.findings_by_assumption == {"A-01": 1}
    assert result.errors == [] and result.uncovered == []
    assert (result.total.positive_cases, result.total.negative_cases) == (2, 2)


def test_false_positive_and_missed_are_counted_per_type_and_listed_per_case():
    findings = {
        "C-1": [finding("C-1", T.QUANTITY_SESSION, "ZZ.00.0010")],  # wrong code
        "C-2": [finding("C-2", T.SIDE_MISSING, "ZZ.10.0010")],
        "C-3": PERFECT["C-3"],
    }
    result = run(CASES, GOLD, findings)
    assert not result.passed
    quantity, side = result.by_type["QUANTITY_SESSION"], result.by_type["SIDE_MISSING"]
    assert (quantity.true_positives, quantity.false_positives, quantity.missed) == (0, 1, 1)
    assert (quantity.precision, quantity.recall) == (0.0, 0.0)
    assert (side.precision, side.recall) == (0.5, 1.0)
    assert [error.case_id for error in result.errors] == ["C-1", "C-2"]
    assert result.errors[0].missed == [("QUANTITY_SESSION", "ZZ.00.0020")]
    assert result.errors[0].false_positives == [("QUANTITY_SESSION", "ZZ.00.0010")]


def test_no_findings_gives_recall_zero_and_undefined_precision():
    result = run(CASES, GOLD, {})
    assert result.total.recall == 0.0 and result.total.precision is None
    assert not result.passed
    assert "n/a" in render_report(result)


def test_findings_of_other_types_are_out_of_scope():
    findings = PERFECT | {"C-2": [finding("C-2", T.SEX, "ZZ.10.0010")]}
    assert run(CASES, GOLD, findings).passed


def test_type_without_negative_case_is_reported_as_uncovered():
    result = run(CASES[:1], gold(C_1=[(T.QUANTITY_SESSION, "ZZ.00.0020")]), PERFECT)
    assert result.uncovered == ["QUANTITY_SESSION", "SIDE_MISSING"]
    assert not result.passed
    assert "Missing eval cases" in render_report(result)


def test_every_case_needs_gold_labels_and_every_label_a_case():
    with pytest.raises(GoldError, match=r"without gold labels: \['C-4'\]"):
        run(CASES, gold(C_1=[], C_2=[], C_3=[]), {})
    with pytest.raises(GoldError, match=r"without a case: \['C-4'\]"):
        run(CASES[:3], GOLD, {})


def test_gold_of_another_catalogue_version_is_rejected():
    other = Gold.model_validate({"catalog_version": "9.9z_999999", "cases": {}})
    with pytest.raises(GoldError, match=r"9\.9z_999999"):
        run([], other, {})


def test_missing_gold_file_says_who_writes_it(tmp_path):
    with pytest.raises(GoldError, match="written by a human"):
        load_gold(tmp_path / "gold.json")


def test_report_is_deterministic_and_findings_are_dumped(tmp_path):
    result = run(CASES, GOLD, PERFECT)
    report = write_results(result, PERFECT, tmp_path)
    assert report.name == f"rules_{VERSION}.md"
    first = report.read_text(encoding="utf-8")
    assert "PASSED" in first and "| `SIDE_MISSING` | 1.00 | 1.00 |" in first
    assert "| A-01 | 1 |" in first
    write_results(result, PERFECT, tmp_path)
    assert report.read_text(encoding="utf-8") == first
    assert (tmp_path / f"rules_{VERSION}_findings.json").is_file()
