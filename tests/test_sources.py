"""Case sources. The mock is reached through a real stdio subprocess."""

import pytest
from test_cli import write_case

from tarifcheck.cases import load_cases
from tarifcheck.sources import (
    FileSource,
    SapMockSource,
    SourceError,
    case_source,
    check_tariff_version,
)

TECHNICAL_VERSION = "0.0t_000000"


@pytest.fixture
def source_dirs(tmp_path, data_dir):
    cases = tmp_path / "cases"
    cases.mkdir()
    write_case(cases, "S-1", [{"code": "ZZ.00.0010"}, {"code": "ZZ.10.0010", "side": "R"}])
    write_case(
        cases, "S-2", [{"code": "ZZ.20.0020", "quantity": 4}], rule_types=["QUANTITY_SESSION"]
    )
    return cases, data_dir


def test_file_is_the_default_source_and_an_unknown_name_is_refused(source_dirs, monkeypatch):
    cases, data_dir = source_dirs
    monkeypatch.delenv("TARIFCHECK_SOURCE", raising=False)
    source = case_source(cases, data_dir)
    assert isinstance(source, FileSource) and source.tariff_version() is None
    assert [case.id for case in source.load_all()] == ["S-1", "S-2"]
    assert source.get("S-2").services[0].quantity == 4
    with pytest.raises(SourceError, match="Unknown case 'nope'"):
        source.get("nope")
    monkeypatch.setenv("TARIFCHECK_SOURCE", "sap")
    with pytest.raises(SourceError, match="Known: file, sap_mock"):
        case_source(cases, data_dir)


def test_tariff_version_of_the_source_must_match_the_catalogue(source_dirs):
    cases, _ = source_dirs
    check_tariff_version(FileSource(cases), "anything")  # files state no version

    class Stated(FileSource):
        def tariff_version(self):
            return "9.9z_000000"

    with pytest.raises(SourceError, match=r"states tariff 9.9z_000000.*catalogue is 1.0"):
        check_tariff_version(Stated(cases), "1.0")


def test_mock_source_gives_the_same_cases_as_the_files(source_dirs, monkeypatch):
    pytest.importorskip("mcp")
    cases, data_dir = source_dirs
    monkeypatch.setenv("TARIFCHECK_SOURCE", "sap_mock")
    monkeypatch.delenv("TARIFCHECK_TARIFF_VERSION", raising=False)
    source = case_source(cases, data_dir)
    assert isinstance(source, SapMockSource)
    from_mock = source.load_all()
    # A source system has no eval knowledge; everything a check needs is identical.
    expected = [
        c.model_copy(update={"rule_types": (), "focus": f"Ambulante Behandlung {c.id}"})
        for c in load_cases(cases)
    ]
    assert from_mock == expected
    assert source.tariff_version() == TECHNICAL_VERSION
    check_tariff_version(source, TECHNICAL_VERSION)
    assert source.get("S-1") == expected[0]
    with pytest.raises(SourceError, match=r"get_case: .*Unknown case 'nope'"):
        source.get("nope")


def test_mock_source_without_the_sdk_names_the_install_command(source_dirs, monkeypatch):
    import builtins

    real_import = builtins.__import__

    def without_mcp(name, *args, **kwargs):
        if name == "mcp":
            raise ModuleNotFoundError("No module named 'mcp'")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_mcp)
    with pytest.raises(SourceError, match=r'pip install -e "\.\[mcp\]"'):
        SapMockSource(*source_dirs).load_all()
