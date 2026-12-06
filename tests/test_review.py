import json
from collections import Counter
from datetime import UTC, datetime

import pytest
from synthetic_workbook import FIXTURE_PATH

from tarifcheck.cases import Case
from tarifcheck.catalog import Catalog
from tarifcheck.claude_checker import CheckerError, CheckResult
from tarifcheck.findings import Evidence, Finding
from tarifcheck.findings import FindingType as T
from tarifcheck.review import (
    COMMENT,
    CONFIRMED,
    REJECTED,
    AuditLog,
    DocCheck,
    build_queue,
    finding_id,
    highlight,
    load_queue,
    save_queue,
)

CATALOG = Catalog.model_validate_json(FIXTURE_PATH.read_text(encoding="utf-8"))
VERSION = CATALOG.meta.technical_version
DOC_CHECK = DocCheck(model="test-model", prompt_version="v1")
DOCUMENTATION = "Testkonsultation,\n  Dauer 12 Minuten.\nKein Testeingriff heute."


def make_case(case_id="R-1", quantity=2) -> Case:
    return Case.model_validate(
        {
            "id": case_id,
            "focus": "Test",
            "patient": {"sex": "female", "age": {"years": 40}},
            "documentation": DOCUMENTATION,
            "services": [{"code": "ZZ.00.0010", "quantity": quantity}],  # at most once
        }
    )


def doc_finding(case_id="R-1", quote="Dauer 12 Minuten.", code="ZZ.00.0010") -> Finding:
    return Finding(
        case_id=case_id,
        type=T.UNSUPPORTED,
        code=code,
        evidence=Evidence.QUOTE if quote else Evidence.NOT_DOCUMENTED,
        quote=quote,
        prompt_version="v1",
        model="test-model",
        message="Test",
        catalog_version=VERSION,
    )


def checker(case: Case) -> CheckResult:
    return CheckResult(findings=[doc_finding(case.id)], drops=Counter(quote_not_verbatim=1))


def clock():
    return datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)


# --- queue ------------------------------------------------------------------------------


def test_queue_without_a_checker_holds_rule_findings_and_says_the_doc_check_did_not_run():
    queue = build_queue([make_case(), make_case("R-2", quantity=1)], CATALOG, clock=clock)
    first, second = queue.entries
    assert [f.type for f in first.rule_findings] == [T.QUANTITY_SESSION]
    assert first.doc_findings == () and not first.doc_check_ran
    assert second.findings == ()
    assert first.catalog_version == VERSION
    assert first.checked_at == "2026-01-02T03:04:05+00:00"


def test_queue_with_a_checker_separates_rule_and_documentation_findings():
    queue = build_queue([make_case()], CATALOG, doc_checker=checker, doc_check=DOC_CHECK)
    entry = queue.entry("R-1")
    assert [f.type for f in entry.rule_findings] == [T.QUANTITY_SESSION]
    assert [f.type for f in entry.doc_findings] == [T.UNSUPPORTED]
    assert entry.doc_check_ran and entry.doc_check == DOC_CHECK
    assert entry.dropped == {"quote_not_verbatim": 1}
    assert queue.entry("unknown") is None


def test_a_failed_documentation_check_is_marked_and_keeps_the_rule_findings():
    def failing(case):
        raise CheckerError(f"{case.id}: no answer (stop_reason refusal)")

    queue = build_queue([make_case()], CATALOG, doc_checker=failing, doc_check=DOC_CHECK)
    entry = queue.entries[0]
    assert "refusal" in entry.doc_check_error and not entry.doc_check_ran
    assert [f.type for f in entry.findings] == [T.QUANTITY_SESSION]


def test_checker_and_its_description_belong_together():
    with pytest.raises(ValueError, match="belong together"):
        build_queue([make_case()], CATALOG, doc_checker=checker)


def test_queue_survives_a_round_trip_through_the_file(tmp_path):
    queue = build_queue([make_case()], CATALOG, doc_checker=checker, doc_check=DOC_CHECK)
    path = tmp_path / "review" / "queue.json"
    save_queue(queue, path)
    assert load_queue(path) == queue


def test_finding_id_changes_with_the_content_of_the_finding():
    assert finding_id(doc_finding()) == finding_id(doc_finding())
    assert finding_id(doc_finding()) != finding_id(doc_finding(quote="Kein Testeingriff heute."))
    assert len(finding_id(doc_finding())) == 12


# --- audit log --------------------------------------------------------------------------


def test_queued_findings_are_logged_once_with_everything_needed_to_trace_them(tmp_path):
    queue = build_queue([make_case()], CATALOG, doc_checker=checker, doc_check=DOC_CHECK)
    log = AuditLog(tmp_path / "audit" / "audit.jsonl", clock=clock)
    assert log.record_queue(queue) == 2
    assert log.record_queue(queue) == 0  # nothing new
    rule, doc = (json.loads(line) for line in log.path.read_text().splitlines())
    assert rule["event"] == doc["event"] == "finding_queued"
    assert rule["finding"]["rule_id"] and rule["finding"]["catalog_version"] == VERSION
    assert doc["finding"]["prompt_version"] == "v1" and doc["finding"]["model"] == "test-model"
    assert doc["finding"]["quote"] == "Dauer 12 Minuten."
    assert doc["finding_id"] == finding_id(doc_finding()) and doc["at"].startswith("2026-01-02")


def test_decisions_are_appended_and_the_latest_one_is_the_state(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl", clock=clock)
    finding = doc_finding()
    assert log.states() == {}
    log.record_decision(finding, CONFIRMED)
    log.record_decision(finding, COMMENT, "  Rückfrage nötig ")
    log.record_decision(finding, REJECTED, "Doch dokumentiert")
    state = log.states()[finding_id(finding)]
    assert state.decision == REJECTED and not state.open
    assert state.comments == ("Rückfrage nötig", "Doch dokumentiert")
    events = log.events()
    assert [event.decision for event in events] == [CONFIRMED, COMMENT, REJECTED]  # history stays
    assert {event.reviewer for event in events} == {"demo"}


def test_a_comment_alone_leaves_the_finding_open(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    log.record_decision(doc_finding(), COMMENT, "Notiz")
    state = log.states()[finding_id(doc_finding())]
    assert state.open and state.comments == ("Notiz",)


def test_invalid_decisions_are_refused_and_nothing_is_written(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    with pytest.raises(ValueError, match="Unknown decision"):
        log.record_decision(doc_finding(), "approved")
    with pytest.raises(ValueError, match="needs text"):
        log.record_decision(doc_finding(), COMMENT, "   ")
    assert not log.path.exists()


def test_a_decision_does_not_carry_over_to_a_changed_finding(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    log.record_decision(doc_finding(), CONFIRMED)
    changed = doc_finding(quote="Kein Testeingriff heute.")
    assert finding_id(changed) not in log.states()


# --- highlighting -----------------------------------------------------------------------


def marked(segments):
    return [segment.text for segment in segments if segment.finding_ids]


def test_highlight_finds_a_quote_across_a_line_break_and_keeps_the_text():
    finding = doc_finding(quote="Testkonsultation, Dauer 12 Minuten.")
    segments = highlight(DOCUMENTATION, [finding])
    assert "".join(segment.text for segment in segments) == DOCUMENTATION
    assert marked(segments) == ["Testkonsultation,\n  Dauer 12 Minuten."]
    assert segments[0].finding_ids == (finding_id(finding),)


def test_highlight_marks_two_quotes_and_shares_an_overlap():
    first = doc_finding(quote="Dauer 12 Minuten.")
    second = doc_finding(quote="12 Minuten. Kein Testeingriff", code="ZZ.10.0010")
    segments = highlight(DOCUMENTATION, [first, second])
    assert "".join(segment.text for segment in segments) == DOCUMENTATION
    assert marked(segments) == ["Dauer ", "12 Minuten.", "\nKein Testeingriff"]
    both = next(segment for segment in segments if segment.text == "12 Minuten.")
    assert both.finding_ids == (finding_id(first), finding_id(second))


def test_highlight_marks_nothing_without_a_quote_or_when_the_quote_is_absent():
    findings = [doc_finding(quote=None), doc_finding(quote="steht nicht im Text")]
    segments = highlight(DOCUMENTATION, findings)
    assert [segment.text for segment in segments] == [DOCUMENTATION]
    assert marked(segments) == []
    assert highlight("", findings) == []


# --- summary ----------------------------------------------------------------------------


def test_summary_counts_open_and_decided_and_tells_unchecked_from_zero(tmp_path):
    from tarifcheck.review import summarize

    rules_only = build_queue([make_case()], CATALOG).entries[0]
    assert summarize(rules_only, {}).doc_findings is None
    entry = build_queue([make_case()], CATALOG, doc_checker=checker, doc_check=DOC_CHECK).entries[0]
    log = AuditLog(tmp_path / "audit.jsonl")
    log.record_decision(entry.doc_findings[0], REJECTED)
    log.record_decision(entry.rule_findings[0], COMMENT, "Notiz")  # still open
    summary = summarize(entry, log.states())
    assert (summary.rule_findings, summary.doc_findings) == (1, 1)
    assert (summary.open, summary.decided) == (1, 1)


# --- committed sample queue (decision D-34) ---------------------------------------------


def test_sample_queue_covers_every_repository_case_with_verbatim_quotes():
    from conftest import REPO_ROOT

    from tarifcheck.cases import load_cases
    from tarifcheck.review import SAMPLE_QUEUE_PATH

    queue = load_queue(REPO_ROOT / SAMPLE_QUEUE_PATH)
    cases = {case.id: case for case in load_cases(REPO_ROOT / "data" / "cases")}
    assert [entry.case_id for entry in queue.entries] == sorted(cases)
    for entry in queue.entries:
        assert entry.doc_check_ran, entry.case_id
        documentation = " ".join(cases[entry.case_id].documentation.split())
        billed = {item.code for item in cases[entry.case_id].services}
        for finding in entry.doc_findings:
            assert finding.case_id == entry.case_id
            assert finding.quote is None or finding.quote in documentation, entry.case_id
            assert (finding.code in billed) == (finding.type is not T.MISSING), entry.case_id
