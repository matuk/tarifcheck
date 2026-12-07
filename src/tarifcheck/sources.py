"""Where cases come from: files, or the SAP-style mock over MCP (INT-05).

    TARIFCHECK_SOURCE=file        # default: JSON files in data/cases
    TARIFCHECK_SOURCE=sap_mock    # the MCP server ``python -m sap_mock_mcp``, synthetic data

Both sources give the same ``Case`` as far as a check needs it: documentation, patient
and billed items. A case from the mock has no eval knowledge: ``difficulty`` and
``rule_types`` are empty and ``focus`` is a neutral subject.
"""

import os
import sys
from pathlib import Path
from typing import Any, Protocol

from tarifcheck.cases import DEFAULT_CASES_DIR, Case, load_case, load_cases
from tarifcheck.catalog import DEFAULT_DATA_DIR

ENV_SOURCE = "TARIFCHECK_SOURCE"
SOURCE_FILE = "file"
SOURCE_SAP_MOCK = "sap_mock"
SOURCES = (SOURCE_FILE, SOURCE_SAP_MOCK)
SERVER_MODULE = "sap_mock_mcp"
PAGE_SIZE = 50
INSTALL_HINT = 'The SAP-style mock needs the MCP SDK: pip install -e ".[mcp]"'


class SourceError(Exception):
    pass


class CaseSource(Protocol):
    name: str

    def load_all(self) -> list[Case]:
        """Every case, ordered by ID."""

    def get(self, case_id: str) -> Case: ...

    def tariff_version(self) -> str | None:
        """The tariff version the source states for its cases, if it states one."""


class FileSource:
    name = SOURCE_FILE

    def __init__(self, directory: Path = DEFAULT_CASES_DIR):
        self.directory = directory

    def load_all(self) -> list[Case]:
        return load_cases(self.directory)

    def get(self, case_id: str) -> Case:
        path = self.directory / f"{case_id}.json"
        if not path.is_file():
            raise SourceError(f"Unknown case {case_id!r} in {self.directory}")
        return load_case(path)

    def tariff_version(self) -> str | None:
        return None


def case_from_mock(detail: dict[str, Any], items: dict[str, Any]) -> Case:
    """Map the answers of ``get_case`` and ``get_service_items`` back to a ``Case``."""
    patient = detail["Patient"]
    age = {"years": patient["AgeYears"], "months": patient["AgeMonths"], "days": patient["AgeDays"]}
    services = [
        {"code": row["TariffCode"], "quantity": row["Quantity"], "side": row["BodySide"]}
        for row in sorted(items["value"], key=lambda row: row["ItemNo"])
    ]
    return Case.model_validate(
        {
            "id": detail["CaseID"],
            "focus": detail["Subject"],
            "patient": {"sex": patient["Sex"], "age": age},
            "documentation": detail["Documentation"],
            "services": services,
        }
    )


def _single_source_error(group: BaseExceptionGroup) -> BaseException:
    """The ``SourceError`` inside a (nested) exception group, else the group itself."""
    matching = group.subgroup(SourceError)
    while isinstance(matching, BaseExceptionGroup):
        matching = matching.exceptions[0]
    return matching or group


class SapMockSource:
    """Reads through the MCP server, started as a subprocess over stdio. Read-only."""

    name = SOURCE_SAP_MOCK

    def __init__(self, directory: Path = DEFAULT_CASES_DIR, data_dir: Path = DEFAULT_DATA_DIR):
        self.directory = directory
        self.data_dir = data_dir
        self._tariff_versions: set[str] = set()

    def _run(self, work):
        """One server process and one session for ``work(call)``."""
        try:
            import anyio
            from mcp import Client, StdioServerParameters
        except ModuleNotFoundError as error:
            raise SourceError(INSTALL_HINT) from error

        environment = {
            "TARIFCHECK_CASES": str(self.directory.resolve()),
            "TARIFCHECK_DATA_DIR": str(self.data_dir.resolve()),
        }
        if os.environ.get("TARIFCHECK_TARIFF_VERSION"):
            environment["TARIFCHECK_TARIFF_VERSION"] = os.environ["TARIFCHECK_TARIFF_VERSION"]
        parameters = StdioServerParameters(
            command=sys.executable, args=["-m", SERVER_MODULE], env=environment
        )

        async def session():
            async with Client(parameters) as client:

                async def call(tool: str, **arguments: Any) -> dict[str, Any]:
                    result = await client.call_tool(tool, arguments)
                    if result.is_error:
                        text = " ".join(getattr(part, "text", "") for part in result.content)
                        raise SourceError(f"SAP-style mock, {tool}: {text}")
                    answer = result.structured_content
                    if not answer or answer.get("mock") is not True:
                        raise SourceError(f"SAP-style mock, {tool}: unexpected answer")
                    return answer

                return await work(call)

        try:
            return anyio.run(session)
        except BaseExceptionGroup as group:
            # The client's task group wraps an error raised inside the session.
            raise _single_source_error(group) from None

    async def _case(self, call, case_id: str) -> Case:
        detail = await call("get_case", case_id=case_id)
        self._tariff_versions.add(detail["TariffVersion"])
        return case_from_mock(detail, await call("get_service_items", case_id=case_id))

    def load_all(self) -> list[Case]:
        async def work(call):
            ids: list[str] = []
            while True:
                page = await call("list_cases", top=PAGE_SIZE, skip=len(ids))
                ids += [header["CaseID"] for header in page["value"]]
                if not page["value"] or len(ids) >= page["count"]:
                    break
            return [await self._case(call, case_id) for case_id in ids]

        return sorted(self._run(work), key=lambda case: case.id)

    def get(self, case_id: str) -> Case:
        return self._run(lambda call: self._case(call, case_id))

    def tariff_version(self) -> str | None:
        """The version stated with the cases read so far. Mixed versions are an error."""
        if len(self._tariff_versions) > 1:
            raise SourceError(f"The mock states several tariff versions: {self._tariff_versions}")
        return next(iter(self._tariff_versions), None)


def source_name() -> str:
    name = os.environ.get(ENV_SOURCE) or SOURCE_FILE
    if name not in SOURCES:
        raise SourceError(f"Unknown ${ENV_SOURCE} {name!r}. Known: {', '.join(SOURCES)}")
    return name


def case_source(
    directory: Path = DEFAULT_CASES_DIR, data_dir: Path = DEFAULT_DATA_DIR
) -> CaseSource:
    """The source chosen by ``TARIFCHECK_SOURCE``."""
    if source_name() == SOURCE_SAP_MOCK:
        return SapMockSource(directory, data_dir)
    return FileSource(directory)


def check_tariff_version(source: CaseSource, catalog_version: str) -> None:
    """Refuse to check cases against another tariff than the one their source states."""
    stated = source.tariff_version()
    if stated is not None and stated != catalog_version:
        raise SourceError(
            f"The source {source.name} states tariff {stated}, the active catalogue is "
            f"{catalog_version}"
        )
