import pytest

from tarifcheck.cases import Case
from tarifcheck.evaluate import (
    DOC_THRESHOLDS,
    Gold,
    GoldError,
    evaluate,
    load_gold,
    load_split,
    render_report,
    write_results,
)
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


# --- gold files per intent, splits, thresholds (INT-01) -------------------------------------


def write_gold(path, cases, version=VERSION):
    import json

    path.write_text(json.dumps({"catalog_version": version, "cases": cases}), encoding="utf-8")


def test_gold_directory_merges_one_file_per_intent(tmp_path):
    write_gold(tmp_path / "gold_INT-01.json", {"A-1": []})
    write_gold(tmp_path / "gold_INT-02.json", {"B-1": [{"type": "SEX", "code": "ZZ.10.0010"}]})
    write_gold(tmp_path / "gold_proposal_INT-03.json", {"X-1": []})  # a proposal is not gold
    merged = load_gold(tmp_path)
    assert set(merged.cases) == {"A-1", "B-1"} and merged.catalog_version == VERSION
    assert load_gold(tmp_path / "gold_INT-01.json").cases == {"A-1": ()}


def test_gold_directory_rejects_conflicts(tmp_path):
    with pytest.raises(GoldError, match="written by a human"):
        load_gold(tmp_path)
    write_gold(tmp_path / "gold_INT-01.json", {"A-1": []})
    write_gold(tmp_path / "gold_INT-02.json", {"A-1": []})
    with pytest.raises(GoldError, match=r"gold_INT-02\.json labels cases again.*A-1"):
        load_gold(tmp_path)
    write_gold(tmp_path / "gold_INT-02.json", {"B-1": []}, version="9.9z_999999")
    with pytest.raises(GoldError, match="different catalogues"):
        load_gold(tmp_path)


def test_split_is_read_by_name(tmp_path):
    path = tmp_path / "splits.json"
    path.write_text('{"dev": ["A-1"], "test": ["A-2", "A-3"]}', encoding="utf-8")
    assert load_split("test", path) == ["A-2", "A-3"]
    with pytest.raises(GoldError, match="Unknown split 'train'"):
        load_split("train", path)
    with pytest.raises(GoldError, match="No splits"):
        load_split("dev", tmp_path / "none.json")


DOC_TYPES = (T.MISSING, T.UNSUPPORTED, T.QUANTITY)


def doc_finding(case_id: str, kind: T, code: str) -> Finding:
    return Finding(case_id=case_id, type=kind, code=code, message="Test", catalog_version=VERSION)


def doc_run(findings, **options):
    """Ten cases expect MISSING, one UNSUPPORTED, one QUANTITY; D-13 is clean."""
    cases = [case(f"D-{n}") for n in range(1, 14)]
    labels = {f"D_{n}": [(T.MISSING, f"ZZ.00.{n:04d}")] for n in range(1, 11)}
    labels |= {"D_11": [(T.UNSUPPORTED, "ZZ.00.0010")], "D_12": [(T.QUANTITY, "ZZ.00.0020")]}
    labels |= {"D_13": [], "OTHER": [(T.SEX, "ZZ.10.0010")]}  # OTHER is not in the split
    return evaluate(
        cases,
        gold(**labels),
        findings,
        mode="claude",
        types=DOC_TYPES,
        catalog_version=VERSION,
        thresholds=DOC_THRESHOLDS,
        subset=True,
        every_case_exercises_every_type=True,
        **options,
    )


def doc_findings(missing=10):
    found = {
        f"D-{n}": [doc_finding(f"D-{n}", T.MISSING, f"ZZ.00.{n:04d}")]
        for n in range(1, missing + 1)
    }
    found["D-11"] = [doc_finding("D-11", T.UNSUPPORTED, "ZZ.00.0010")]
    found["D-12"] = [doc_finding("D-12", T.QUANTITY, "ZZ.00.0020")]
    return found


def test_documentation_thresholds_tolerate_one_miss_in_ten_but_not_two():
    one_missed = doc_run(doc_findings(missing=9))
    assert one_missed.by_type["MISSING"].recall == 0.9 and one_missed.passed
    assert one_missed.uncovered == []  # every case is a negative case for the other types
    assert one_missed.by_type["QUANTITY"].negative_cases == 12
    two_missed = doc_run(doc_findings(missing=8))
    assert two_missed.by_type["MISSING"].recall == 0.8 and not two_missed.passed


def test_documentation_thresholds_on_precision():
    findings = doc_findings()
    findings["D-13"] = [doc_finding("D-13", T.MISSING, "ZZ.40.0010")]
    result = doc_run(findings)  # 10 of 11 reported MISSING are right
    assert round(result.by_type["MISSING"].precision, 2) == 0.91 and result.passed
    findings["D-13"].append(doc_finding("D-13", T.QUANTITY, "ZZ.40.0010"))
    assert doc_run(findings).by_type["QUANTITY"].precision == 0.5
    assert not doc_run(findings).passed


def test_failed_case_fails_the_run_and_guardrail_drops_are_reported(tmp_path):
    result = doc_run(
        doc_findings(),
        label="claude_test-model_v0_dev",
        details={"Split": "`dev`", "Model": "`test-model`"},
        dropped={"quote_not_verbatim": 2},
        failed_cases={"D-13": "D-13: no answer (stop_reason refusal)"},
    )
    assert not result.passed
    report = write_results(result, {}, tmp_path)
    assert report.name == "claude_test-model_v0_dev.md"
    text = report.read_text(encoding="utf-8")
    assert "precision >= 0.85 and recall >= 0.90" in text
    assert "- Model: `test-model`" in text
    assert "| `quote_not_verbatim` | 2 |" in text
    assert "**D-13**: D-13: no answer" in text


def test_rule_report_has_no_guardrail_section():
    assert "guardrails" not in render_report(run(CASES, GOLD, PERFECT))
