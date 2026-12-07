"""Comparison report, built from result files only."""

import pytest

from tarifcheck.cases import Case
from tarifcheck.evaluate import DOC_THRESHOLDS, Gold, GoldError, evaluate, write_results
from tarifcheck.findings import Finding
from tarifcheck.findings import FindingType as T
from tarifcheck.report import load_runs, render_comparison, write_comparison

VERSION = "0.0t_000000"
DOC_TYPES = (T.MISSING, T.UNSUPPORTED, T.QUANTITY)


def case(case_id: str, *difficulty: str) -> Case:
    return Case.model_validate(
        {
            "id": case_id,
            "focus": "Test",
            "difficulty": list(difficulty),
            "patient": {"sex": "male", "age": {"years": 50}},
            "documentation": "Synthetischer Testfall.",
            "services": [{"code": "ZZ.00.0010"}],
        }
    )


CASES = [case("R-1", "negation"), case("R-2", "negation", "quantity"), case("R-3", "clean")]
GOLD = Gold.model_validate(
    {
        "catalog_version": VERSION,
        "cases": {
            "R-1": [{"type": "UNSUPPORTED", "code": "ZZ.00.0010"}],
            "R-2": [{"type": "QUANTITY", "code": "ZZ.00.0010"}],
            "R-3": [],
        },
    }
)


def finding(case_id: str, kind: T, code: str = "ZZ.00.0010") -> Finding:
    return Finding(case_id=case_id, type=kind, code=code, message="Test", catalog_version=VERSION)


def run(tmp_path, findings, *, mode, system, label, split="dev", **options):
    result = evaluate(
        CASES,
        GOLD,
        findings,
        mode=mode,
        types=DOC_TYPES,
        catalog_version=VERSION,
        subset=True,
        every_case_exercises_every_type=True,
        system=system,
        split=split,
        label=label,
        details={"Split": f"`{split}`"},
        **options,
    )
    write_results(result, findings, tmp_path)
    return result


@pytest.fixture
def results(tmp_path):
    baseline = {"R-2": [finding("R-2", T.QUANTITY)], "R-3": [finding("R-3", T.MISSING)]}
    claude = {"R-1": [finding("R-1", T.UNSUPPORTED)], "R-2": [finding("R-2", T.QUANTITY)]}
    usage = {"input_tokens": 30, "cache_read_input_tokens": 270, "output_tokens": 60}
    doc = {"mode": "claude", "thresholds": DOC_THRESHOLDS}
    run(tmp_path, baseline, mode="baseline", system="keyword-baseline v1",
        label="baseline_v1_dev", thresholds=None)  # fmt: skip
    run(tmp_path, claude, system="model-b doc_check_v1", label="claude_b_v1_dev",
        dropped={"quote_not_verbatim": 1}, usage=usage, seconds={"median": 3.2, "max": 11.0},
        **doc)  # fmt: skip
    run(tmp_path, claude, system="model-a doc_check_v1", label="claude_a_v1_dev", usage=usage,
        **doc)  # fmt: skip
    run(tmp_path, claude, system="model-a doc_check_v1", label="claude_a_v1_test",
        split="test", **doc)  # fmt: skip
    return tmp_path


def test_result_file_holds_the_metrics_per_difficulty(results):
    import json

    data = json.loads((results / "baseline_v1_dev.json").read_text(encoding="utf-8"))
    assert data["passed"] is True and data["thresholds"] is None  # a reference run has no target
    assert data["by_difficulty"]["negation"] == {
        "cases": 2, "expected": 2, "correct": 1, "false_positives": 0,
    }  # fmt: skip
    assert data["by_difficulty"]["clean"]["false_positives"] == 1


def test_runs_of_a_split_are_loaded_with_the_baseline_first(results):
    runs = load_runs("dev", results)
    assert [r.system for r in runs] == [
        "keyword-baseline v1",
        "model-a doc_check_v1",
        "model-b doc_check_v1",
    ]
    assert [r.system for r in load_runs("test", results)] == ["model-a doc_check_v1"]
    with pytest.raises(GoldError, match="No eval results for split 'train'"):
        load_runs("train", results)


def test_comparison_shows_every_system_per_type_and_per_difficulty(results):
    text = render_comparison(load_runs("dev", results))
    header = "| Finding type | keyword-baseline v1 | model-a doc_check_v1 | model-b doc_check_v1 |"
    assert header in text
    assert "| `UNSUPPORTED` | n/a / 0.00 (0 of 1, 0 FP) | 1.00 / 1.00 (1 of 1, 0 FP) |" in text
    assert "| **all** | 0.50 / 0.50 (1 of 2, 1 FP) | 1.00 / 1.00 (2 of 2, 0 FP) |" in text
    assert "| `negation` | 2 | 0.50 (1 of 2), 0 FP | 1.00 (2 of 2), 0 FP |" in text
    assert "| keyword-baseline v1 | none, reference run | n/a |" in text
    assert "| model-b doc_check_v1 | `quote_not_verbatim` 1 | 0 |" in text
    assert "| model-b doc_check_v1 | 100 | 90% | 20 | 3.2 | 11.0 |" in text  # per case
    assert "| model-a doc_check_v1 | 100 | 90% | 20 | n/a | n/a |" in text  # run was not timed


def test_comparison_file_is_deterministic(results):
    path = write_comparison("dev", results)
    assert path.name == f"comparison_{VERSION}_dev.md"
    first = path.read_text(encoding="utf-8")
    assert write_comparison("dev", results).read_text(encoding="utf-8") == first
