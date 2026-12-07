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


# --- documentation check (INT-01): the Claude client is replaced, no network ---------------


class FakeClient:
    """Answers like ``client.messages.parse``, with one prepared report per call."""

    def __init__(self, *reports, stop_reason="end_turn"):
        from types import SimpleNamespace

        self.calls = 0
        self._reports = reports
        self._stop_reason = stop_reason
        self.messages = SimpleNamespace(parse=self._parse)

    def _parse(self, **request):
        from types import SimpleNamespace

        from tarifcheck.claude_checker import Report

        findings = self._reports[self.calls] if self.calls < len(self._reports) else []
        self.calls += 1
        return SimpleNamespace(
            stop_reason=self._stop_reason,
            model=request["model"],
            parsed_output=Report.model_validate({"findings": findings}),
            usage=SimpleNamespace(
                input_tokens=5,
                cache_creation_input_tokens=0,
                cache_read_input_tokens=100,
                output_tokens=7,
            ),
        )


def reported(kind, code, quote=None, quantity=None):
    return {
        "type": kind,
        "code": code,
        "evidence": "quote" if quote else "not_documented",
        "quote": quote,
        "documented_quantity": quantity,
    }


@pytest.fixture
def doc_project(project, monkeypatch):
    """Three documentation cases in the dev split, with gold labels and a prompt."""
    common, _, tmp_path = project
    monkeypatch.delenv("TARIFCHECK_MODEL", raising=False)
    cases = tmp_path / "cases"
    services = [{"code": "ZZ.00.0010"}, {"code": "ZZ.20.0020"}]
    for case_id in ("D-1", "D-2", "D-3"):
        write_case(cases, case_id, services)
    labels = {
        "D-1": [{"type": "MISSING", "code": "ZZ.40.0010"}],
        "D-2": [
            {"type": "UNSUPPORTED", "code": "ZZ.20.0020"},
            {"type": "QUANTITY", "code": "ZZ.00.0010"},
        ],
        "D-3": [],
    }
    gold = {"catalog_version": TECHNICAL_VERSION, "cases": labels}
    (tmp_path / "gold_INT-01.json").write_text(json.dumps(gold))
    (tmp_path / "gold_INT-02.json").write_text((tmp_path / "gold.json").read_text())
    (tmp_path / "gold.json").unlink()
    (tmp_path / "splits.json").write_text(json.dumps({"dev": ["D-1", "D-2", "D-3"], "test": []}))
    prompts = tmp_path / "prompts"
    prompts.mkdir()
    (prompts / "doc_check_v1.md").write_text("Synthetic instructions.")
    shared = ["--prompts", str(prompts)]
    evaluation = [
        *common, "eval", "--mode", "claude", "--cases", str(cases), "--gold", str(tmp_path),
        "--splits", str(tmp_path / "splits.json"), "--out", str(tmp_path / "results"), *shared,
    ]  # fmt: skip

    def use(client):
        monkeypatch.setattr("tarifcheck.cli._make_client", lambda: client)
        return client

    return common, evaluation, shared, tmp_path, use


PERFECT_REPORTS = (
    [reported("MISSING", "ZZ.40.0010", "Synthetischer Testfall")],
    [
        reported("UNSUPPORTED", "ZZ.20.0020"),
        reported("QUANTITY", "ZZ.00.0010", "Testfall", quantity=2),
    ],
    [],
)


def test_eval_claude_scores_the_split_and_writes_the_report(doc_project, capsys, monkeypatch):
    _, evaluation, _, tmp_path, use = doc_project
    client = use(FakeClient(*PERFECT_REPORTS))
    ticks = iter([0.0, 9.0, 10.0, 12.5, 20.0, 24.0])  # start and end of three requests
    monkeypatch.setattr("tarifcheck.cli._clock", lambda: next(ticks))
    assert main([*evaluation, "--split", "dev"]) == 0
    assert client.calls == 3
    captured = capsys.readouterr()
    assert "3 cases, precision 1.0, recall 1.0" in captured.out and "PASSED" in captured.out
    assert "D-1: 1 findings, 0 dropped, 100 tokens from cache, 9.0 s" in captured.err
    report = tmp_path / "results" / "claude_claude-sonnet-5-5_v1_dev.md"
    text = report.read_text(encoding="utf-8")
    assert "- Prompt: `doc_check_v1`" in text and "- Model: `claude-sonnet-5-5`" in text
    assert "cache_read_input_tokens 300" in text
    assert "- Seconds per case: median 4.0, max 9.0" in text
    metrics = json.loads(report.with_suffix(".json").read_text(encoding="utf-8"))
    assert metrics["seconds"] == {"max": 9.0, "median": 4.0}
    assert "| `MISSING` | 1.00 | 1.00 | 1 | 0 | 0 | 1 | 2 |" in text
    assert "Every reported code is in the catalogue, every quote is verbatim." in text


def test_eval_claude_reports_dropped_findings_and_fails_below_the_thresholds(doc_project, capsys):
    _, evaluation, _, tmp_path, use = doc_project
    invented = [reported("MISSING", "ZZ.40.0010", "frei erfundenes Zitat")]
    use(FakeClient(invented, *PERFECT_REPORTS[1:]))
    assert main([*evaluation, "--split", "dev"]) == 1
    text = (tmp_path / "results" / "claude_claude-sonnet-5-5_v1_dev.md").read_text("utf-8")
    assert "| `quote_not_verbatim` | 1 |" in text
    assert "missed: `MISSING` on `ZZ.40.0010`" in text and "FAILED" in text


def test_eval_claude_counts_a_refusal_as_a_failed_case(doc_project, capsys):
    _, evaluation, _, tmp_path, use = doc_project
    use(FakeClient(stop_reason="refusal"))
    assert main([*evaluation, "--split", "dev"]) == 1
    assert "D-1: FAILED D-1: no answer (stop_reason refusal)" in capsys.readouterr().err
    text = (tmp_path / "results" / "claude_claude-sonnet-5-5_v1_dev.md").read_text("utf-8")
    assert "**D-3**: D-3: no answer (stop_reason refusal)" in text


def test_eval_claude_needs_a_known_split_and_uses_the_model_from_the_environment(
    doc_project, monkeypatch, capsys
):
    _, evaluation, _, tmp_path, use = doc_project
    client = use(FakeClient(*PERFECT_REPORTS))
    assert main(evaluation) == 2
    assert "needs --split" in capsys.readouterr().err
    assert main([*evaluation, "--split", "train"]) == 2
    assert "Unknown split 'train'" in capsys.readouterr().err
    assert client.calls == 0
    monkeypatch.setenv("TARIFCHECK_MODEL", "another-model")
    assert main([*evaluation, "--split", "dev"]) == 0
    assert (tmp_path / "results" / "claude_another-model_v1_dev.md").is_file()


def test_eval_rules_reads_the_gold_directory(doc_project, capsys):
    common, _, _, tmp_path, _ = doc_project
    arguments = ["eval", "--mode", "rules", "--cases", str(tmp_path / "cases")]
    arguments += ["--gold", str(tmp_path), "--out", str(tmp_path / "results")]
    assert main([*common, *arguments]) == 1  # correct, but most rule types have no case here
    assert "5 cases, precision 1.0, recall 1.0" in capsys.readouterr().out


def test_check_with_claude_adds_documentation_findings(doc_project, capsys):
    common, _, shared, tmp_path, use = doc_project
    use(FakeClient([reported("UNSUPPORTED", "ZZ.00.0010")]))
    case_file = str(tmp_path / "cases" / "T-1.json")
    assert main([*common, "check", case_file, "--with-claude", *shared]) == 0
    findings = json.loads(capsys.readouterr().out)
    assert [(f["type"], f["code"]) for f in findings] == [
        ("FLAT_RATE_MIX", "Z98.01A"),
        ("UNSUPPORTED", "ZZ.00.0010"),
    ]
    assert findings[1]["evidence"] == "not_documented"
    assert findings[1]["prompt_version"] == "v1"


def test_api_error_is_reported_without_a_traceback(doc_project, capsys):
    import anthropic

    _, evaluation, _, _, use = doc_project

    def parse(**_):
        raise anthropic.AnthropicError("no credentials")

    client = FakeClient()
    client.messages.parse = parse
    use(client)
    assert main([*evaluation, "--split", "dev"]) == 2
    assert "error: Claude API: AnthropicError: no credentials" in capsys.readouterr().err


def test_eval_baseline_and_report_run_offline(doc_project, capsys):
    common, evaluation, _, tmp_path, use = doc_project
    baseline = [arg if arg != "claude" else "baseline" for arg in evaluation]
    assert main([*baseline, "--split", "dev"]) == 0  # a reference run never fails on quality
    assert "3 cases" in capsys.readouterr().out
    assert (tmp_path / "results" / "baseline_v1_dev.json").is_file()
    assert main(baseline) == 2
    assert "--mode baseline needs --split" in capsys.readouterr().err

    use(FakeClient(*PERFECT_REPORTS))
    assert main([*evaluation, "--split", "dev"]) == 0
    capsys.readouterr()
    out = ["--out", str(tmp_path / "results")]
    assert main([*common, "report", "--split", "dev", *out]) == 0
    text = (tmp_path / "results" / f"comparison_{TECHNICAL_VERSION}_dev.md").read_text("utf-8")
    assert "| Finding type | keyword-baseline v1 | claude-sonnet-5-5 doc_check_v1 |" in text
    assert main([*common, "report", "--split", "test", *out]) == 2
    assert "No eval results for split 'test'" in capsys.readouterr().err


# --- review queue (INT-04) -----------------------------------------------------------------


def queue_arguments(common, tmp_path):
    paths = ["--queue", str(tmp_path / "review" / "queue.json")]
    paths += ["--audit", str(tmp_path / "audit" / "audit.jsonl")]
    return [*common, "queue", "--cases", str(tmp_path / "cases"), *paths]


def test_queue_with_rules_only_writes_the_queue_and_the_audit_log(project, capsys):
    from tarifcheck.review import load_queue

    common, _, tmp_path = project
    assert main(queue_arguments(common, tmp_path)) == 0
    assert "2 cases, 1 findings (rules only), 1 new in the audit log" in capsys.readouterr().out
    queue = load_queue(tmp_path / "review" / "queue.json")
    assert [(e.case_id, len(e.findings), e.doc_check) for e in queue.entries] == [
        ("T-1", 1, None),
        ("T-2", 0, None),
    ]
    assert main(queue_arguments(common, tmp_path)) == 0  # a second run logs nothing twice
    assert "0 new in the audit log" in capsys.readouterr().out
    assert len((tmp_path / "audit" / "audit.jsonl").read_text().splitlines()) == 1


def test_queue_with_claude_adds_documentation_findings_for_the_chosen_case(doc_project, capsys):
    from tarifcheck.review import load_queue

    common, _, shared, tmp_path, use = doc_project
    client = use(FakeClient([reported("UNSUPPORTED", "ZZ.00.0010")]))
    arguments = [*queue_arguments(common, tmp_path), "--with-claude", "--case", "T-1", *shared]
    assert main(arguments) == 0
    assert "rules and claude-sonnet-5-5 doc_check_v1" in capsys.readouterr().out
    (entry,) = load_queue(tmp_path / "review" / "queue.json").entries
    assert client.calls == 1 and entry.doc_check.model == "claude-sonnet-5-5"
    assert [f.type.value for f in entry.findings] == ["FLAT_RATE_MIX", "UNSUPPORTED"]


def test_queue_marks_a_refused_case_and_rejects_an_unknown_case(doc_project, capsys):
    from tarifcheck.review import load_queue

    common, _, shared, tmp_path, use = doc_project
    use(FakeClient(stop_reason="refusal"))
    arguments = [*queue_arguments(common, tmp_path), "--with-claude", "--case", "T-1", *shared]
    assert main(arguments) == 0
    assert "without a usable answer: ['T-1']" in capsys.readouterr().out
    (entry,) = load_queue(tmp_path / "review" / "queue.json").entries
    assert entry.doc_check_error and len(entry.findings) == 1
    assert main([*queue_arguments(common, tmp_path), "--case", "nope"]) == 2
    assert "Unknown cases: ['nope']" in capsys.readouterr().err


# --- case source (INT-05) ------------------------------------------------------------------


def test_check_and_queue_read_through_the_mock_when_it_is_the_source(project, monkeypatch, capsys):
    pytest.importorskip("mcp")
    from tarifcheck.review import load_queue

    common, _, tmp_path = project
    monkeypatch.setenv("TARIFCHECK_SOURCE", "sap_mock")
    cases = ["--cases", str(tmp_path / "cases")]
    assert main([*common, "check", "T-1", *cases]) == 0  # a case ID, not a file
    findings = json.loads(capsys.readouterr().out)
    assert [(f["type"], f["code"]) for f in findings] == [("FLAT_RATE_MIX", "Z98.01A")]

    assert main(queue_arguments(common, tmp_path)) == 0
    assert "Source: sap_mock." in capsys.readouterr().out
    from_mock = load_queue(tmp_path / "review" / "queue.json")
    monkeypatch.setenv("TARIFCHECK_SOURCE", "file")
    assert main(queue_arguments(common, tmp_path)) == 0
    from_files = load_queue(tmp_path / "review" / "queue.json")
    assert [e.findings for e in from_mock.entries] == [e.findings for e in from_files.entries]

    monkeypatch.setenv("TARIFCHECK_SOURCE", "sap_mock")
    assert main([*common, "check", "nope", *cases]) == 2
    assert "Unknown case 'nope'" in capsys.readouterr().err


def test_an_unknown_source_is_reported(project, monkeypatch, capsys):
    common, _, tmp_path = project
    monkeypatch.setenv("TARIFCHECK_SOURCE", "excel")
    assert main(queue_arguments(common, tmp_path)) == 2
    assert "Unknown $TARIFCHECK_SOURCE 'excel'" in capsys.readouterr().err
