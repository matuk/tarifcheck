"""The SAP-style mock server, called in process. Skipped without the extra "mcp"."""

import json

import anyio
import pytest
from conftest import write_registry
from synthetic_workbook import TECHNICAL_VERSION
from test_cli import write_case

pytest.importorskip("mcp")

from mcp import Client

from sap_mock_mcp.schema import NOTICE
from sap_mock_mcp.server import TOOL_NAMES, build_server


@pytest.fixture
def server(tmp_path, workbook_path, monkeypatch):
    monkeypatch.delenv("TARIFCHECK_TARIFF_VERSION", raising=False)
    data_dir = tmp_path / "tariff"
    data_dir.mkdir()
    write_registry(data_dir, {"test": (workbook_path, TECHNICAL_VERSION)})
    cases = tmp_path / "cases"
    cases.mkdir()
    write_case(cases, "M-1", [{"code": "ZZ.00.0010"}, {"code": "ZZ.10.0010", "side": "L"}])
    write_case(cases, "M-2", [{"code": "ZZ.20.0020", "quantity": 3}])
    write_case(cases, "M-3", [{"code": "ZZ.20.0020"}])
    return build_server(cases, data_dir)


def call(server, tool=None, **arguments):
    async def session():
        async with Client(server) as client:
            if tool is None:
                return client.instructions, (await client.list_tools()).tools
            return await client.call_tool(tool, arguments)

    return anyio.run(session)


def test_the_server_offers_exactly_three_read_only_tools_and_says_it_is_a_mock(server):
    instructions, tools = call(server)
    assert tuple(sorted(tool.name for tool in tools)) == tuple(sorted(TOOL_NAMES))
    assert NOTICE in instructions
    for tool in tools:
        assert tool.annotations.read_only_hint is True
        assert "SAP-style mock, synthetic data" in tool.description


def test_list_cases_pages_through_all_cases_with_the_total_count(server):
    first = call(server, "list_cases", top=2).structured_content
    assert (first["mock"], first["notice"]) == (True, NOTICE)
    assert (first["count"], first["top"], first["skip"]) == (3, 2, 0)
    assert [header["CaseID"] for header in first["value"]] == ["M-1", "M-2"]
    assert first["value"][0] == {
        "CaseID": "M-1",
        "Subject": "Ambulante Behandlung M-1",  # never the focus of the case file
        "ItemCount": 2,
        "TariffVersion": TECHNICAL_VERSION,
    }
    rest = call(server, "list_cases", top=2, skip=2).structured_content
    assert [header["CaseID"] for header in rest["value"]] == ["M-3"]
    assert call(server, "list_cases", top=0).is_error


def test_get_case_holds_documentation_sex_and_age_but_no_identifying_data(server):
    detail = call(server, "get_case", case_id="M-1").structured_content
    assert (detail["mock"], detail["notice"]) == (True, NOTICE)
    assert detail["Documentation"] == "Synthetischer Testfall."
    assert detail["Patient"] == {"Sex": "female", "AgeYears": 30, "AgeMonths": 0, "AgeDays": 0}
    assert detail["TariffVersion"] == TECHNICAL_VERSION
    text = json.dumps(detail).lower()
    assert not any(word in text for word in ("birth", "geburt", "name", "insurance", "ahv"))


def test_get_service_items_numbers_the_billed_lines(server):
    items = call(server, "get_service_items", case_id="M-1").structured_content
    assert items["mock"] is True and items["CaseID"] == "M-1"
    assert items["value"] == [
        {"ItemNo": 1, "TariffCode": "ZZ.00.0010", "Quantity": 1, "BodySide": None},
        {"ItemNo": 2, "TariffCode": "ZZ.10.0010", "Quantity": 1, "BodySide": "L"},
    ]


@pytest.mark.parametrize("tool", ["get_case", "get_service_items"])
def test_an_unknown_case_is_an_error_not_an_empty_answer(server, tool):
    result = call(server, tool, case_id="nope")
    assert result.is_error
    assert "Unknown case 'nope'" in result.content[0].text
