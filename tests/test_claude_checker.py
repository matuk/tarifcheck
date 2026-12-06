"""Documentation check, offline: a fake client stands in for the Claude API."""

from types import SimpleNamespace

import pytest
from synthetic_workbook import FIXTURE_PATH

from tarifcheck import claude_checker as cc
from tarifcheck.cases import Case
from tarifcheck.catalog import Catalog
from tarifcheck.findings import Evidence
from tarifcheck.findings import FindingType as T

CONSULTATION, MINUTE, PLAIN, SERIES = "ZZ.00.0010", "ZZ.00.0020", "ZZ.20.0020", "ZZ.40.0010"
DOCUMENTATION = (
    "Testkonsultation von 12 Minuten.\nEine Testserie wurde durchgeführt,\n"
    "auf die Testleistung wurde verzichtet."
)
PROMPT = cc.Prompt(version="v0", text="Synthetic instructions.")


@pytest.fixture(scope="module")
def catalog() -> Catalog:
    return Catalog.model_validate_json(FIXTURE_PATH.read_text(encoding="utf-8"))


@pytest.fixture
def case() -> Case:
    return Case.model_validate(
        {
            "id": "D-1",
            "focus": "Test",
            "patient": {"sex": "female", "age": {"years": 40}},
            "documentation": DOCUMENTATION,
            "services": [
                {"code": CONSULTATION},
                {"code": MINUTE, "quantity": 5},
                {"code": PLAIN},
                {"code": "Z98.01A"},  # not a TARDOC position
            ],
        }
    )


def reported(kind, code, quote=None, quantity=None, evidence=None):
    return cc.ReportedFinding(
        type=kind,
        code=code,
        evidence=evidence or ("quote" if quote is not None else "not_documented"),
        quote=quote,
        documented_quantity=quantity,
    )


def guard(case, catalog, *findings):
    report = cc.Report(findings=list(findings))
    return cc.apply_guardrails(report, case, catalog, prompt_version="v0", model="test-model")


class FakeClient:
    """Records the request and answers like ``client.messages.parse``."""

    def __init__(self, *findings, stop_reason="end_turn", parsed=True):
        self.requests = []
        self.messages = SimpleNamespace(parse=self._parse)
        self._response = SimpleNamespace(
            stop_reason=stop_reason,
            model="test-model-2026",
            parsed_output=cc.Report(findings=list(findings)) if parsed else None,
            usage=SimpleNamespace(
                input_tokens=10,
                cache_creation_input_tokens=None,
                cache_read_input_tokens=900,
                output_tokens=20,
            ),
        )

    def _parse(self, **request):
        self.requests.append(request)
        return self._response


# --- guardrails ---------------------------------------------------------------------------


def test_valid_findings_of_all_three_types_are_kept(case, catalog):
    findings, drops = guard(
        case,
        catalog,
        reported("MISSING", SERIES, "Eine Testserie wurde durchgeführt"),
        reported("UNSUPPORTED", PLAIN, "auf die Testleistung wurde verzichtet"),
        reported("QUANTITY", MINUTE, "Testkonsultation von 12 Minuten", quantity=7),
    )
    assert not drops
    assert [f.key for f in findings] == [
        ("MISSING", SERIES),
        ("UNSUPPORTED", PLAIN),
        ("QUANTITY", MINUTE),
    ]
    missing, unsupported, quantity = findings
    assert missing.type is T.MISSING and missing.billed_quantity is None
    assert "dokumentiert, aber nicht erfasst" in missing.message and "Testserie" in missing.message
    assert unsupported.evidence is Evidence.QUOTE
    assert "spricht dagegen" in unsupported.message
    assert (quantity.billed_quantity, quantity.documented_quantity) == (5, 7)
    assert "Menge 5 erfasst, laut Dokumentation 7" in quantity.message
    for finding in findings:
        assert finding.quote in " ".join(DOCUMENTATION.split())
        assert (finding.prompt_version, finding.model) == ("v0", "test-model")
        assert finding.catalog_version == catalog.meta.technical_version
        assert finding.rule_id is None and finding.sources == ()


def test_unsupported_without_quote_is_marked_as_not_documented(case, catalog):
    findings, drops = guard(case, catalog, reported("UNSUPPORTED", PLAIN))
    assert not drops
    assert findings[0].evidence is Evidence.NOT_DOCUMENTED and findings[0].quote is None
    assert "nicht dokumentiert" in findings[0].message


def test_quote_may_span_a_line_break_but_nothing_else(case, catalog):
    spanning = "Eine Testserie wurde durchgeführt, auf die Testleistung"
    findings, drops = guard(case, catalog, reported("MISSING", SERIES, spanning))
    assert findings[0].quote == spanning and not drops


@pytest.mark.parametrize(
    ("finding", "reason"),
    [
        (reported("MISSING", "ZZ.99.9999", "Eine Testserie"), cc.DROP_UNKNOWN_CODE),
        (reported("MISSING", "AA.00.0010", "Eine Testserie"), cc.DROP_UNKNOWN_CODE),
        (reported("UNSUPPORTED", "Z98.01A"), cc.DROP_UNKNOWN_CODE),  # flat rate, billed
        (reported("MISSING", PLAIN, "auf die Testleistung"), cc.DROP_ALREADY_BILLED),
        (reported("UNSUPPORTED", SERIES), cc.DROP_NOT_BILLED),
        (reported("QUANTITY", SERIES, "Eine Testserie", quantity=2), cc.DROP_NOT_BILLED),
        (reported("MISSING", SERIES, "Eine Testserie wurde gemacht"), cc.DROP_QUOTE_NOT_VERBATIM),
        (reported("MISSING", SERIES, "eine testserie"), cc.DROP_QUOTE_NOT_VERBATIM),
        (reported("MISSING", SERIES, "  "), cc.DROP_QUOTE_NOT_VERBATIM),
        (reported("MISSING", SERIES, None, evidence="quote"), cc.DROP_QUOTE_NOT_VERBATIM),
        (reported("MISSING", SERIES), cc.DROP_NO_QUOTE),
        (reported("QUANTITY", MINUTE, quantity=7), cc.DROP_NO_QUOTE),
        (reported("QUANTITY", MINUTE, "12 Minuten"), cc.DROP_QUANTITY),
        (reported("QUANTITY", MINUTE, "12 Minuten", quantity=5), cc.DROP_QUANTITY),
        (reported("QUANTITY", MINUTE, "12 Minuten", quantity=-1), cc.DROP_QUANTITY),
    ],
)
def test_findings_that_do_not_hold_are_dropped_with_a_reason(case, catalog, finding, reason):
    findings, drops = guard(case, catalog, finding)
    assert findings == [] and drops == {reason: 1}


def test_one_finding_per_type_and_code(case, catalog):
    twice = reported("MISSING", SERIES, "Eine Testserie")
    findings, drops = guard(case, catalog, twice, twice)
    assert len(findings) == 1 and drops == {cc.DROP_DUPLICATE: 1}


def test_quantity_compares_with_the_sum_of_the_billed_lines(catalog):
    case = Case.model_validate(
        {
            "id": "D-2",
            "focus": "Test",
            "patient": {"sex": "male", "age": {"years": 40}},
            "documentation": "Drei Testserien.",
            "services": [{"code": SERIES, "quantity": 2}, {"code": SERIES, "quantity": 1}],
        }
    )
    finding = reported("QUANTITY", SERIES, "Drei Testserien", quantity=3)
    assert guard(case, catalog, finding) == ([], {cc.DROP_QUANTITY: 1})


# --- request ------------------------------------------------------------------------------


def test_request_caches_the_catalogue_and_binds_the_answer_to_the_schema(case, catalog):
    request = cc.build_request(case, catalog, PROMPT, "some-model")
    catalogue, instructions = request["system"]
    assert catalogue["cache_control"] == {"type": "ephemeral"}
    assert "cache_control" not in instructions and instructions["text"] == PROMPT.text
    assert request["output_format"] is cc.Report
    assert request["model"] == "some-model"
    assert "tool_choice" not in request and "tools" not in request  # decision D-17
    assert request["output_config"] == {"effort": cc.EFFORT}


def test_catalogue_block_has_one_line_per_position(catalog):
    lines = cc.catalog_block(catalog).splitlines()
    assert len(lines) == len(catalog.positions) + 3
    assert "ZZ.00.0010\tH\tTestkonsultation, erste 5 Min." in lines
    assert cc.catalog_block(catalog) == cc.catalog_block(catalog)  # stable, so it caches


def test_case_message_holds_documentation_and_billed_lines_but_no_patient_data(case, catalog):
    message = cc.build_request(case, catalog, PROMPT, "m")["messages"][0]["content"]
    assert DOCUMENTATION in message
    assert "ZZ.00.0020\t5\t-\t+ Testkonsultation, jede weitere 1 Min." in message
    assert "Z98.01A\t1\t-\t(not in catalogue)" in message
    assert "female" not in message and "40" not in message


def test_schema_is_closed():
    schema = cc.Report.model_json_schema()
    item = schema["$defs"]["ReportedFinding"]
    assert schema["additionalProperties"] is False and item["additionalProperties"] is False
    assert set(item["required"]) == set(item["properties"])
    assert item["properties"]["type"]["enum"] == ["MISSING", "UNSUPPORTED", "QUANTITY"]


# --- check --------------------------------------------------------------------------------


def test_check_applies_the_guardrails_and_names_the_answering_model(case, catalog):
    client = FakeClient(
        reported("MISSING", SERIES, "Eine Testserie wurde durchgeführt"),
        reported("MISSING", "ZZ.99.9999", "Eine Testserie"),
        reported("UNSUPPORTED", PLAIN, "frei erfunden"),
    )
    result = cc.check_case_with_claude(case, catalog, client=client, prompt=PROMPT, model="m")
    assert [f.key for f in result.findings] == [("MISSING", SERIES)]
    assert result.findings[0].model == "test-model-2026"  # from the response (decision D-21)
    assert result.drops == {cc.DROP_UNKNOWN_CODE: 1, cc.DROP_QUOTE_NOT_VERBATIM: 1}
    assert result.usage["cache_read_input_tokens"] == 900
    assert result.usage["cache_creation_input_tokens"] == 0
    assert len(client.requests) == 1 and client.requests[0]["model"] == "m"


def test_empty_report_is_a_clean_case(case, catalog):
    result = cc.check_case_with_claude(case, catalog, client=FakeClient(), prompt=PROMPT)
    assert result.findings == [] and not result.drops


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
def test_refusal_or_truncated_answer_is_an_error_not_a_clean_case(case, catalog, stop_reason):
    client = FakeClient(stop_reason=stop_reason)
    with pytest.raises(cc.CheckerError, match=stop_reason):
        cc.check_case_with_claude(case, catalog, client=client, prompt=PROMPT)


def test_answer_without_structured_output_is_an_error(case, catalog):
    with pytest.raises(cc.CheckerError, match="structured output"):
        cc.check_case_with_claude(case, catalog, client=FakeClient(parsed=False), prompt=PROMPT)


# --- prompt -------------------------------------------------------------------------------


def test_prompt_is_loaded_by_version(tmp_path):
    (tmp_path / "doc_check_v7.md").write_text("Instructions.\n", encoding="utf-8")
    assert cc.load_prompt("v7", tmp_path) == cc.Prompt(version="v7", text="Instructions.")
    with pytest.raises(FileNotFoundError, match="doc_check_v8"):
        cc.load_prompt("v8", tmp_path)


def test_repository_prompt_names_the_three_finding_types_and_no_tariff_code():
    import re

    from conftest import REPO_ROOT

    prompt = cc.load_prompt(directory=REPO_ROOT / "prompts")
    assert prompt.version == cc.DEFAULT_PROMPT_VERSION
    assert all(kind in prompt.text for kind in ("MISSING", "UNSUPPORTED", "QUANTITY"))
    assert not re.search(r"[A-Z]{2}\.\d{2}\.\d{4}", prompt.text)  # no hard-coded codes
