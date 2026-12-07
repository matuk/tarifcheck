"""The MCP server: three read-only tools over the synthetic cases.

    python -m sap_mock_mcp        # stdio

There is no tool that writes. Cases come from ``TARIFCHECK_CASES`` (default
``data/cases``), the tariff version from the registry in ``TARIFCHECK_DATA_DIR``.
"""

import os
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from sap_mock_mcp.schema import (
    NOTICE,
    CaseDetail,
    CaseHeader,
    CaseList,
    PatientData,
    ServiceItemList,
    ServiceItemRow,
)
from tarifcheck.cases import DEFAULT_CASES_DIR, Case, load_cases
from tarifcheck.catalog import DEFAULT_DATA_DIR
from tarifcheck.tariff_import import SOURCES_FILENAME, load_sources

SERVER_NAME = "sap-mock"
ENV_CASES = "TARIFCHECK_CASES"
ENV_DATA_DIR = "TARIFCHECK_DATA_DIR"
ENV_TARIFF_VERSION = "TARIFCHECK_TARIFF_VERSION"
TOOL_NAMES = ("list_cases", "get_case", "get_service_items")
MAX_PAGE = 200
REPO_ROOT = Path(__file__).resolve().parents[2]
READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True)
INSTRUCTIONS = (
    f"{NOTICE} Read-only service data of outpatient cases for the tarifcheck demo: "
    "case headers, clinical documentation (German) and the billed TARDOC service items. "
    "All cases are invented; there is no patient data."
)


def _resolve(variable: str, default: Path) -> Path:
    """From the environment, else relative to the working directory, else to the repository.

    A client such as Claude Desktop starts the server outside the repository.
    """
    if os.environ.get(variable):
        return Path(os.environ[variable])
    return default if default.exists() else REPO_ROOT / default


def tariff_version(data_dir: Path) -> str:
    """The technical version of the tariff the cases are billed with, from the registry."""
    sources = load_sources(data_dir / SOURCES_FILENAME)
    version = os.environ.get(ENV_TARIFF_VERSION)
    if version is None:
        if len(sources) != 1:
            raise ValueError(f"Several tariff versions are known, set ${ENV_TARIFF_VERSION}")
        version = next(iter(sources))
    return sources[version].technical_version


def subject(case: Case) -> str:
    """A neutral subject. The ``focus`` of a case file names the expected finding and
    is eval knowledge that a source system would not have, so the mock never serves it."""
    return f"Ambulante Behandlung {case.id}"


def _header(case: Case, version: str) -> CaseHeader:
    return CaseHeader(
        CaseID=case.id, Subject=subject(case), ItemCount=len(case.services), TariffVersion=version
    )


def build_server(cases_dir: Path, data_dir: Path) -> MCPServer:
    server = MCPServer(SERVER_NAME, instructions=INSTRUCTIONS, log_level="WARNING")

    def find(case_id: str) -> Case:
        for case in load_cases(cases_dir):
            if case.id == case_id:
                return case
        raise ToolError(f"Unknown case {case_id!r}. Use list_cases to see the case IDs.")

    @server.tool(annotations=READ_ONLY)
    def list_cases(top: int = 50, skip: int = 0) -> CaseList:
        """List the outpatient cases (SAP-style mock, synthetic data), paged with top and skip.

        Returns case headers with the number of billed items and the tariff version, and
        the total count of cases.
        """
        if not 1 <= top <= MAX_PAGE or skip < 0:
            raise ToolError(f"top must be 1 to {MAX_PAGE} and skip must not be negative")
        cases, version = load_cases(cases_dir), tariff_version(data_dir)
        page = cases[skip : skip + top]
        return CaseList(
            count=len(cases), top=top, skip=skip, value=tuple(_header(c, version) for c in page)
        )

    @server.tool(annotations=READ_ONLY)
    def get_case(case_id: str) -> CaseDetail:
        """Read one case (SAP-style mock, synthetic data): header, sex and age of the
        patient, the clinical documentation as German free text, and the tariff version."""
        case = find(case_id)
        age = case.patient.age
        return CaseDetail(
            CaseID=case.id,
            Subject=subject(case),
            TariffVersion=tariff_version(data_dir),
            Patient=PatientData(
                Sex=case.patient.sex, AgeYears=age.years, AgeMonths=age.months, AgeDays=age.days
            ),
            Documentation=case.documentation,
        )

    @server.tool(annotations=READ_ONLY)
    def get_service_items(case_id: str) -> ServiceItemList:
        """Read the billed service items of one case (SAP-style mock, synthetic data):
        TARDOC or flat-rate code, quantity and body side per item."""
        case = find(case_id)
        rows = tuple(
            ServiceItemRow(
                ItemNo=number,
                TariffCode=item.code,
                Quantity=item.quantity,
                BodySide=item.side.value if item.side else None,
            )
            for number, item in enumerate(case.services, start=1)
        )
        return ServiceItemList(CaseID=case.id, value=rows)

    return server


def main() -> None:
    server = build_server(
        _resolve(ENV_CASES, DEFAULT_CASES_DIR), _resolve(ENV_DATA_DIR, DEFAULT_DATA_DIR)
    )
    server.run("stdio")
