import json
import shutil

import pytest
from conftest import write_registry
from synthetic_workbook import FLAT_RATE_VERSION, TECHNICAL_VERSION, build_flat_rate_workbook

from tarifcheck.cli import ENV_TARIFF_VERSION, main
from tarifcheck.tariff_import import run_import


def write_case(directory, case_id, services, rule_types=()):
    case = {
        "id": case_id,
        "focus": "Test",
        "rule_types": list(rule_types),
        "patient": {"sex": "female", "age": {"years": 30}},
        "documentation": "Synthetischer Testfall.",
        "services": services,
    }
    path = directory / f"{case_id}.json"
    path.write_text(json.dumps(case), encoding="utf-8")
    return path


@pytest.fixture
def project(tmp_path, workbook_path, monkeypatch):
    """Imported synthetic tariff with flat rates, two cases and their gold labels."""
    monkeypatch.delenv(ENV_TARIFF_VERSION, raising=False)
    data_dir = tmp_path / "tariff"
    data_dir.mkdir()
    flat_rates = build_flat_rate_workbook(tmp_path / "flat_rates.xlsx")
    write_registry(
        data_dir,
        {"test": (workbook_path, TECHNICAL_VERSION)},
        flat_rates=(flat_rates, FLAT_RATE_VERSION),
    )
    run_import("test", data_dir=data_dir, file=workbook_path, flat_rates_file=flat_rates)

    cases = tmp_path / "cases"
    cases.mkdir()
    write_case(cases, "T-1", [{"code": "ZZ.00.0010"}, {"code": "Z98.01A"}], ["FLAT_RATE_MIX"])
    write_case(cases, "T-2", [{"code": "Z98.01A"}], ["FLAT_RATE_MIX"])
    gold = tmp_path / "gold.json"
    labels = {"T-1": [{"type": "FLAT_RATE_MIX", "code": "Z98.01A"}], "T-2": []}
    gold.write_text(json.dumps({"catalog_version": TECHNICAL_VERSION, "cases": labels}))
    common = ["--data-dir", str(data_dir)]
    evaluation = ["eval", "--mode", "rules", "--cases", str(cases), "--gold", str(gold)]
    return common, [*evaluation, "--out", str(tmp_path / "results")], tmp_path


def test_check_prints_findings_as_json(project, capsys):
    common, _, tmp_path = project
    assert main([*common, "check", str(tmp_path / "cases" / "T-1.json")]) == 0
    findings = json.loads(capsys.readouterr().out)
    assert [(f["type"], f["code"]) for f in findings] == [("FLAT_RATE_MIX", "Z98.01A")]
    assert findings[0]["catalog_version"] == TECHNICAL_VERSION


def test_eval_fails_while_finding_types_lack_cases(project, capsys):
    common, evaluation, tmp_path = project
    assert main([*common, *evaluation]) == 1  # precision and recall 1.0, but 11 types uncovered
    output = capsys.readouterr().out
    assert "precision 1.0, recall 1.0" in output and "FAILED" in output
    report = (tmp_path / "results" / f"rules_{TECHNICAL_VERSION}.md").read_text(encoding="utf-8")
    assert "| `FLAT_RATE_MIX` | 1.00 | 1.00 | 1 | 0 | 0 | 1 | 1 |" in report


def test_eval_without_gold_file_is_an_error(project, capsys):
    common, evaluation, tmp_path = project
    (tmp_path / "gold.json").unlink()
    assert main([*common, *evaluation]) == 2
    assert "written by a human" in capsys.readouterr().err


def test_eval_requires_labels_for_every_case_unless_asked(project, capsys):
    common, evaluation, tmp_path = project
    write_case(tmp_path / "cases", "T-3", [{"code": "ZZ.00.0010"}])
    assert main([*common, *evaluation]) == 2
    assert "Cases without gold labels: ['T-3']" in capsys.readouterr().err
    assert main([*common, *evaluation, "--labelled-only"]) == 1


def test_unknown_tariff_version(project, capsys):
    common, evaluation, _ = project
    assert main([*common, "--tariff-version", "9.9", *evaluation]) == 2
    assert "Unknown tariff version '9.9'" in capsys.readouterr().err


def test_tariff_version_from_the_environment(project, monkeypatch, capsys):
    common, evaluation, _ = project
    monkeypatch.setenv(ENV_TARIFF_VERSION, "9.9")
    assert main([*common, *evaluation]) == 2
    monkeypatch.setenv(ENV_TARIFF_VERSION, "test")
    assert main([*common, *evaluation]) == 1


def test_catalogue_not_imported(project, capsys):
    common, evaluation, tmp_path = project
    shutil.rmtree(tmp_path / "tariff" / TECHNICAL_VERSION)
    assert main([*common, *evaluation]) == 2
    assert "tarifcheck.tariff_import" in capsys.readouterr().err
