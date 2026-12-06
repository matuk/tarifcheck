import io
import subprocess
import tomllib
from pathlib import Path

import pytest
from conftest import REPO_ROOT, write_registry
from synthetic_workbook import (
    CHAPTER_RULE,
    FLAT_RATE_VERSION,
    POSITIONS,
    TECHNICAL_VERSION,
    _position,
    build_flat_rate_workbook,
    build_workbook,
    synthetic_flat_rate_source,
    synthetic_source,
)

from tarifcheck import tariff_import
from tarifcheck.catalog import RefKind, RuleKind, load_catalog, load_flat_rates
from tarifcheck.tariff_import import (
    TariffImportError,
    build_catalog,
    build_flat_rates,
    fetch_source,
    load_flat_rate_sources,
    load_sources,
    main,
    run_import,
    sha256_of,
)


@pytest.fixture
def built(workbook_path):
    return build_catalog(workbook_path, synthetic_source())


# --- reading and building ---------------------------------------------------------------


def test_positions_are_read_and_empty_rows_ignored(built):
    catalog, report = built
    assert [p.code for p in catalog.positions] == [row[0] for row in POSITIONS]
    assert report.positions == 17
    assert report.positions_by_type == {"B": 1, "H": 11, "R": 2, "Z": 3}
    assert report.positions_without_rules == ["ZZ.20.0020", "ZZ.20.0030"]


def test_columns_are_typed_and_cleaned(built):
    catalog, _ = built
    supplement = catalog.get("ZZ.00.0020")
    assert supplement.title == "+ Testkonsultation, jede weitere 1 Min."
    assert supplement.type == "Z"
    assert supplement.chapter == "ZZ.00"
    assert supplement.parents == ("ZZ.00.0010",)
    assert supplement.al == 10.5 and supplement.ipl == 8.0
    assert isinstance(supplement.ipl, float)
    assert supplement.predecessors == ("00.0010", "00.0020")
    assert supplement.sparte == "0001"
    assert supplement.time_lies == 5
    assert catalog.get("ZZ.10.0020").changeover_time == 10
    percentage = catalog.get("ZZ.20.0010")
    assert percentage.al is None and percentage.ipl is None


def test_predecessor_stored_as_number_is_restored(tmp_path):
    row = _position("ZZ.00.0010", "Test", "H", [])
    row[10] = 0.006  # the source file stores a single code "00.0060" as a number
    path = build_workbook(tmp_path / "numeric.xlsx", positions=[row])
    catalog, report = build_catalog(path, synthetic_source())
    assert catalog.get("ZZ.00.0010").predecessors == ("00.0060",)
    assert report.malformed_predecessors == 0


def test_rule_lines_are_split_on_the_excel_line_break(built):
    catalog, report = built
    assert [rule.kind for rule in catalog.get("ZZ.10.0010").rules] == [
        RuleKind.QUANTITY,
        RuleKind.SIDE_REQUIRED,
        RuleKind.SEX,
        RuleKind.AGE,
        RuleKind.QUANTITY,
        RuleKind.CUMULABLE,
    ]
    assert report.rule_lines == 33
    assert all("_x000D_" not in rule.raw for p in catalog.positions for rule in p.rules)


def test_chapter_rule_is_on_every_position_of_the_chapter(built):
    catalog, report = built
    for code in catalog.chapters["ZZ.00"].codes:
        scoped = [r for r in catalog.get(code).rules if r.scope.kind is RefKind.CHAPTER]
        assert [(r.scope.ref, r.raw) for r in scoped] == [("ZZ.00", CHAPTER_RULE)]
    assert report.scoped_rules == 5
    assert report.scoped_rules_complete == 5
    assert report.scoped_rules_incomplete == []


def test_scoped_rule_missing_on_a_member_is_reported(tmp_path):
    positions = [list(row) for row in POSITIONS]
    positions[2][16] = "Nicht kumulierbar mit ZZ.00.0010 Testkonsultation"  # drop the chapter rule
    path = build_workbook(tmp_path / "incomplete.xlsx", positions=positions)
    _, report = build_catalog(path, synthetic_source())
    assert report.scoped_rules_complete == 4
    assert len(report.scoped_rules_incomplete) == 1
    assert report.scoped_rules_incomplete[0].startswith("ZZ.00: Nicht kumulierbar mit ZZ.10.0010")
    assert "(2 of 3 positions)" in report.scoped_rules_incomplete[0]


def test_chapters_are_hierarchical(built):
    catalog, _ = built
    assert catalog.chapters["ZZ.10"].codes == ("ZZ.10.0010", "ZZ.10.0020")
    assert catalog.chapters["ZZ"].codes == tuple(p.code for p in catalog.positions)
    assert catalog.chapters["ZZ.00"].title == "Testgrundleistungen"


def test_service_group_with_a_chapter_member_is_expanded(built):
    catalog, report = built
    assert catalog.service_groups["LG-902"].codes == ("ZZ.00.0030", "ZZ.10.0010", "ZZ.10.0020")
    assert catalog.service_groups["LG-902"].title == "Testgruppe mit Kapitel"
    assert report.dangling_group_members == []


def test_general_interpretations_are_kept_as_rule_sources(built):
    catalog, _ = built
    assert catalog.general_interpretations["15"].title == "Testregeln zur Anwendung"
    assert catalog.general_interpretations["15"].text == "Synthetischer Text.\nZweite Zeile."
    assert set(catalog.general_interpretations) == {"6", "15", "16", "17"}


def test_meta(built):
    catalog, _ = built
    assert catalog.meta.technical_version == TECHNICAL_VERSION
    assert catalog.meta.tariff_version == "test"
    assert catalog.meta.valid_from == "2000-01-01"
    assert catalog.meta.export_date == "2000-01-02"


def test_report_counts(built):
    _, report = built
    assert report.rule_lines == 33
    assert report.rules_by_kind == {
        "age": 2,
        "cumulable": 5,
        "not_cumulable": 11,
        "only_cumulable": 1,
        "other": 1,
        "quantity": 7,
        "sex": 2,
        "side_required": 1,
        "supplement_to": 3,
    }
    assert sum(report.rules_in_demo_by_kind.values()) == 31  # not: "other", "pro 90 Tage"
    assert report.rules_in_demo_by_kind["quantity"] == 6
    assert report.parsed_share == 0.9697
    assert report.other_lines == {"Eine Testregel ohne bekanntes Muster": 1}
    assert report.limit_units == {"Hauptleistung": 2, "N Tage": 1, "Seite": 1, "Sitzung": 3}
    assert report.targets_by_kind == {"chapter": 5, "position": 15, "service_group": 1}
    assert sum(report.needs_interpretation.values()) == 1
    assert report.dangling_targets == []
    assert set(report.parent_mismatches) == {"ZZ.40.0040"}  # open question A-04


def test_dangling_target_is_reported(tmp_path):
    positions = [list(row) for row in POSITIONS]
    positions[6][16] = "Nicht kumulierbar mit ZZ.99.9999 Gibt es nicht"
    path = build_workbook(tmp_path / "dangling.xlsx", positions=positions)
    _, report = build_catalog(path, synthetic_source())
    assert report.dangling_targets == ["ZZ.20.0020/1: ZZ.99.9999"]


def test_parent_column_differing_from_supplement_rules_is_reported(tmp_path):
    positions = [list(row) for row in POSITIONS]
    positions[1][8] = "ZZ.00.0010_x000D_\nZZ.00.0030"
    path = build_workbook(tmp_path / "parents.xlsx", positions=positions)
    catalog, report = build_catalog(path, synthetic_source())
    assert catalog.get("ZZ.00.0020").parents == ("ZZ.00.0010", "ZZ.00.0030")
    assert report.parent_mismatches["ZZ.00.0020"] == {
        "parent_column": ["ZZ.00.0010", "ZZ.00.0030"],
        "supplement_to_rules": ["ZZ.00.0010"],
    }


# --- stopping on a wrong file -----------------------------------------------------------


def test_technical_version_mismatch_stops_the_import(workbook_path):
    with pytest.raises(TariffImportError, match="Technical version mismatch"):
        build_catalog(workbook_path, synthetic_source(technical_version="9.9z_999999"))


def test_missing_sheet_stops_the_import(workbook_path):
    from openpyxl import load_workbook

    workbook = load_workbook(workbook_path)
    del workbook["Kapitel"]
    workbook.save(workbook_path)
    with pytest.raises(TariffImportError, match="'Kapitel' is missing"):
        build_catalog(workbook_path, synthetic_source())


def test_missing_column_stops_the_import(workbook_path):
    from openpyxl import load_workbook

    workbook = load_workbook(workbook_path)
    workbook["Tarifpositionen"]["I5"] = "Umbenannt"  # the "Typ" header
    workbook.save(workbook_path)
    with pytest.raises(TariffImportError, match="Columns missing in Tarifpositionen: Typ"):
        build_catalog(workbook_path, synthetic_source())


def test_tampered_file_stops_the_import_and_writes_nothing(data_dir, workbook_path):
    with workbook_path.open("ab") as handle:
        handle.write(b"tampered")
    with pytest.raises(TariffImportError, match="SHA-256 mismatch"):
        run_import("test", data_dir=data_dir, file=workbook_path)
    assert not (data_dir / TECHNICAL_VERSION).exists()


def test_cli_exit_codes(data_dir, workbook_path, capsys):
    arguments = ["--version", "test", "--data-dir", str(data_dir), "--file", str(workbook_path)]
    assert main(arguments) == 0
    output = capsys.readouterr().out
    assert f"TARDOC {TECHNICAL_VERSION}, SHA-256 verified: {sha256_of(workbook_path)}" in output
    assert "Positions: 17" in output

    with workbook_path.open("ab") as handle:
        handle.write(b"tampered")
    assert main(arguments) == 1
    assert "SHA-256 mismatch" in capsys.readouterr().err


# --- version as a parameter -------------------------------------------------------------


def test_import_writes_a_versioned_catalogue(data_dir, workbook_path):
    report = run_import("test", data_dir=data_dir, file=workbook_path)
    catalog = load_catalog(TECHNICAL_VERSION, data_dir)
    assert catalog.meta.sha256 == sha256_of(workbook_path) == report.sha256
    assert len(catalog.positions) == report.positions == 17
    assert (data_dir / TECHNICAL_VERSION / "import_report.json").is_file()


def test_second_version_imports_into_its_own_directory(tmp_path, workbook_path):
    other_version = "0.1t_111111"
    other_path = build_workbook(tmp_path / "other.xlsx", version=other_version)
    data_dir = tmp_path / "two_versions"
    data_dir.mkdir()
    write_registry(
        data_dir,
        {"test": (workbook_path, TECHNICAL_VERSION), "next": (other_path, other_version)},
    )
    run_import("test", data_dir=data_dir, file=workbook_path)
    run_import("next", data_dir=data_dir, file=other_path)
    assert load_catalog(TECHNICAL_VERSION, data_dir).meta.tariff_version == "test"
    assert load_catalog(other_version, data_dir).meta.tariff_version == "next"


def test_file_of_another_version_is_rejected(tmp_path, data_dir):
    other_path = build_workbook(tmp_path / "other.xlsx", version="0.1t_111111")
    with pytest.raises(TariffImportError, match="SHA-256 mismatch"):
        run_import("test", data_dir=data_dir, file=other_path)


def test_unknown_version(data_dir):
    with pytest.raises(
        TariffImportError, match=r"Unknown tariff version '2\.0'\. Known versions: test"
    ):
        run_import("2.0", data_dir=data_dir)


def test_import_is_deterministic(data_dir, workbook_path):
    catalog_file = data_dir / TECHNICAL_VERSION / "catalog.json"
    run_import("test", data_dir=data_dir, file=workbook_path)
    first = catalog_file.read_bytes()
    run_import("test", data_dir=data_dir, file=workbook_path)
    assert catalog_file.read_bytes() == first


def test_no_version_url_or_checksum_in_the_code():
    registry = REPO_ROOT / "data" / "tariff" / "sources.toml"
    code = "".join(p.read_text(encoding="utf-8") for p in (REPO_ROOT / "src").rglob("*.py"))
    for source in load_sources(registry).values():
        for pinned in (source.technical_version, source.url, source.sha256, source.file):
            assert pinned not in code
    for source in load_flat_rate_sources(registry).values():
        for pinned in (source.url, source.sha256, source.file):
            assert pinned not in code


# --- flat rates (Annex A1) --------------------------------------------------------------


@pytest.fixture
def flat_rate_path(tmp_path):
    return build_flat_rate_workbook(tmp_path / "flat_rates.xlsx")


@pytest.fixture
def data_dir_with_flat_rates(tmp_path, workbook_path, flat_rate_path):
    directory = tmp_path / "tariff_with_flat_rates"
    directory.mkdir()
    write_registry(
        directory,
        {"test": (workbook_path, TECHNICAL_VERSION)},
        flat_rates=(flat_rate_path, FLAT_RATE_VERSION),
    )
    return directory


def test_flat_rates_are_read_with_their_chapter(flat_rate_path):
    flat_rates = build_flat_rates(flat_rate_path, synthetic_flat_rate_source())
    assert [(fr.code, fr.title, fr.chapter) for fr in flat_rates.flat_rates] == [
        ("Z98.01A", "Testpauschale A", "Cap98: Testkapitel"),
        ("Z98.01B", "Testpauschale B", "Cap98: Testkapitel"),
        ("Z99.10A", "Testpauschale C", "Cap99: Zweites Testkapitel"),
    ]
    assert flat_rates.meta.version == FLAT_RATE_VERSION
    assert flat_rates.has_code("Z99.10A") and not flat_rates.has_code("I")
    assert flat_rates.get("Z98.01B").title == "Testpauschale B"


def test_flat_rate_version_mismatch_stops_the_import(flat_rate_path):
    with pytest.raises(TariffImportError, match="Flat-rate version mismatch"):
        build_flat_rates(flat_rate_path, synthetic_flat_rate_source(printed_version="v9.9z"))


def test_unexpected_flat_rate_code_stops_the_import(tmp_path):
    path = build_flat_rate_workbook(tmp_path / "odd.xlsx", rows=[("ZZ.00.0010", "Kein Format")])
    with pytest.raises(TariffImportError, match="Unexpected flat-rate code"):
        build_flat_rates(path, synthetic_flat_rate_source())


def test_import_writes_flat_rates_next_to_the_catalogue(
    data_dir_with_flat_rates, workbook_path, flat_rate_path, capsys
):
    arguments = [
        "--version", "test", "--data-dir", str(data_dir_with_flat_rates),
        "--file", str(workbook_path), "--flat-rates-file", str(flat_rate_path),
    ]  # fmt: skip
    assert main(arguments) == 0
    assert f"Flat rates {FLAT_RATE_VERSION}: 3 codes" in capsys.readouterr().out
    flat_rates = load_flat_rates(TECHNICAL_VERSION, data_dir_with_flat_rates)
    assert flat_rates.meta.sha256 == sha256_of(flat_rate_path)
    assert len(flat_rates.flat_rates) == 3


def test_tampered_flat_rate_file_stops_the_import_and_writes_nothing(
    data_dir_with_flat_rates, workbook_path, flat_rate_path
):
    with flat_rate_path.open("ab") as handle:
        handle.write(b"tampered")
    with pytest.raises(TariffImportError, match="SHA-256 mismatch"):
        run_import(
            "test",
            data_dir=data_dir_with_flat_rates,
            file=workbook_path,
            flat_rates_file=flat_rate_path,
        )
    assert not (data_dir_with_flat_rates / TECHNICAL_VERSION).exists()


def test_version_without_flat_rates_has_none(data_dir, workbook_path):
    report = run_import("test", data_dir=data_dir, file=workbook_path)
    assert report.flat_rate_version is None and report.flat_rates == 0
    assert load_flat_rates(TECHNICAL_VERSION, data_dir) is None


# --- download ---------------------------------------------------------------------------


@pytest.fixture
def downloads(monkeypatch, workbook_path):
    """Replace the network: every download returns the synthetic workbook."""
    calls = []

    def fake_urlopen(request, timeout):
        calls.append(request.full_url)
        return io.BytesIO(workbook_path.read_bytes())

    monkeypatch.setattr(tariff_import.urllib.request, "urlopen", fake_urlopen)
    return calls


def test_download_verifies_and_stores_the_file(downloads, workbook_path, tmp_path):
    source = synthetic_source(sha256=sha256_of(workbook_path))
    dest = fetch_source(source, tmp_path / "cache" / source.file)
    assert dest.read_bytes() == workbook_path.read_bytes()
    assert downloads == [source.url]


def test_verified_copy_is_not_downloaded_again(downloads, workbook_path, tmp_path):
    source = synthetic_source(sha256=sha256_of(workbook_path))
    dest = tmp_path / "cache" / source.file
    fetch_source(source, dest)
    fetch_source(source, dest)
    assert len(downloads) == 1


def test_download_with_wrong_checksum_is_discarded(downloads, tmp_path):
    source = synthetic_source()  # checksum of zeros
    dest = tmp_path / "cache" / source.file
    with pytest.raises(TariffImportError, match="SHA-256 mismatch"):
        fetch_source(source, dest)
    assert list(dest.parent.iterdir()) == []


def test_download_requires_https(downloads, tmp_path):
    source = synthetic_source(url="http://example.invalid/file.xlsx")
    with pytest.raises(TariffImportError, match="non-HTTPS"):
        fetch_source(source, tmp_path / source.file)
    assert downloads == []


def test_import_without_file_downloads_into_the_version_directory(downloads, data_dir):
    run_import("test", data_dir=data_dir)
    assert (data_dir / TECHNICAL_VERSION / "source" / "synthetic.xlsx").is_file()
    assert (data_dir / TECHNICAL_VERSION / "catalog.json").is_file()
    assert downloads == ["https://example.invalid/synthetic.xlsx"]


# --- repository -------------------------------------------------------------------------


def test_registry_agrees_with_sources_md():
    tariff_dir = REPO_ROOT / "data" / "tariff"
    with (tariff_dir / "sources.toml").open("rb") as handle:
        entries = tomllib.load(handle)["sources"]
    record = (tariff_dir / "SOURCES.md").read_text(encoding="utf-8")
    assert entries
    for version, entry in entries.items():
        assert f"--version {version}" in record
        for key in ("file", "technical_version", "url", "sha256"):
            assert entry[key] in record, f"{version}: {key} differs from SOURCES.md"
    with (tariff_dir / "sources.toml").open("rb") as handle:
        flat_rates = tomllib.load(handle)["flat_rates"]
    assert {entry["flat_rates"] for entry in entries.values()} <= set(flat_rates)
    for version, entry in flat_rates.items():
        for key in ("file", "printed_version", "url", "sha256"):
            assert entry[key] in record, f"flat rates {version}: {key} differs from SOURCES.md"


def test_no_tariff_files_are_tracked_in_git():
    try:
        result = subprocess.run(
            ["git", "ls-files"], cwd=REPO_ROOT, capture_output=True, text=True, check=True
        )
    except OSError, subprocess.CalledProcessError:
        pytest.skip("not a git checkout")
    tracked = [Path(line) for line in result.stdout.splitlines()]
    assert not [path for path in tracked if path.suffix.lower() in {".xlsx", ".xls"}]
    generated = [p for p in tracked if p.parts[:2] == ("data", "tariff") and len(p.parts) > 3]
    assert not generated
