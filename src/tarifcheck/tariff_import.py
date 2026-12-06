"""Download and import the TARDOC catalogue (Annex A2, published by OAAT AG).

    python -m tarifcheck.tariff_import --version <version>

The tariff version is a parameter: file name, URL, technical version and SHA-256
come from ``data/tariff/sources.toml``. The import stops if the checksum or the
technical version printed in the file differs from the registry. The original file
and the generated catalogue stay local (decision D-05) and are not committed.

A TARDOC version can name the catalogue of outpatient flat rates (Annex A1) that is
in force with it. Only its codes and titles are imported, so that the rule check can
tell a flat-rate code from an unknown code.

Out of scope: taxpoints and grouping of flat rates, LKAAT and grouper logic.
"""

import argparse
import hashlib
import itertools
import os
import re
import shutil
import sys
import tomllib
import urllib.request
from collections import Counter
from datetime import date, datetime
from pathlib import Path

from openpyxl import load_workbook
from pydantic import BaseModel

from tarifcheck.catalog import (
    CATALOG_FILENAME,
    DEFAULT_DATA_DIR,
    FLAT_RATES_FILENAME,
    Catalog,
    CatalogMeta,
    FlatRate,
    FlatRateCatalog,
    FlatRateMeta,
    GeneralInterpretation,
    Group,
    Position,
    Ref,
    RefKind,
    Rule,
    RuleKind,
    RuleSource,
    dump_catalog,
)
from tarifcheck.tariff_rule_parser import parse_rule_line, split_scope

SOURCES_FILENAME = "sources.toml"
REPORT_FILENAME = "import_report.json"

# Sheet and column names as printed in the OAAT file.
SHEET_CONTENTS = "Inhalt"
SHEET_POSITIONS = "Tarifpositionen"
SHEET_CHAPTERS = "Kapitel"
SHEET_SERVICE_GROUPS = "Leistungsgruppen"
SHEET_GENERAL_INTERPRETATIONS = "Generelle Interpretationen"

COL_CODE = "L-Nummer"
COL_TITLE = "Bezeichnung"
COL_INTERPRETATION = "Interpretation"
COL_AL = "AL (normiert)"
COL_IPL = "IPL (normiert)"
COL_DIGNITY = "Qualitative Dignität"
COL_MANDATORY = "Pflichtleistung"
COL_TYPE = "Typ"
COL_PARENT = "Parent"
COL_CHAPTER = "Kapitel"
COL_PREDECESSOR = "Vorgängerposition"
COL_SPARTE = "Sparte"
COL_TIME_LIES = "Zeit LieS"
COL_TIME_ROOM = "Zeit Raum"
COL_CHANGEOVER = "Wechselzeit"
COL_IAK = "Interventions-Aufwandklasse (IAK)"
COL_RULES = "Regeln bezogen auf die Tarifmechanik"
POSITION_COLUMNS = (
    COL_CODE, COL_TITLE, COL_INTERPRETATION, COL_AL, COL_IPL, COL_DIGNITY, COL_MANDATORY,
    COL_TYPE, COL_PARENT, COL_CHAPTER, COL_PREDECESSOR, COL_SPARTE, COL_TIME_LIES,
    COL_TIME_ROOM, COL_CHANGEOVER, COL_IAK, COL_RULES,
)  # fmt: skip

COL_CHAPTER_ID = "Kapitel Nr."
COL_GROUP_ID = "LG-Nr."
COL_GROUP_TITLES = ("Bezeichnung", "Bezeichung")  # the source file misspells this header
COL_GI_ID = "GI-Nr."

# Catalogue of outpatient flat rates (Annex A1).
SHEET_FLAT_RATES = "Tarifkatalog"
COL_FLAT_RATE_CODE = "Tarifposition"
COL_FLAT_RATE_TITLE = "Bezeichnung der Tarifposition"

_VERSION_RE = re.compile(r"TARDOC (\S+)")
_FLAT_RATE_VERSION_RE = re.compile(r"v\d+\.\d+[a-z]?")
_FLAT_RATE_CODE_RE = re.compile(r"[A-Z]\d{2}\.\d{2}[A-Z]")
# Rows that are neither a flat rate nor a chapter heading: column numbers, footnotes.
_FLAT_RATE_SKIP_RE = re.compile(r"[IVX]+|\[\d+\]")
_POSITION_CODE_RE = re.compile(r"[A-Z]{2}\.\d{2}\.\d{4}")
_TARMED_CODE_RE = re.compile(r"\d{2}\.\d{4}")
_EXCEL_CR = "_x000D_"  # carriage return as escaped by Excel


class TariffImportError(Exception):
    """The import cannot continue. Nothing is written."""


class TariffSource(BaseModel):
    version: str
    file: str
    technical_version: str
    url: str
    sha256: str
    flat_rates: str | None = None  # key of the flat-rate catalogue in force with this version


class FlatRateSource(BaseModel):
    version: str
    file: str
    printed_version: str
    url: str
    sha256: str


class ImportReport(BaseModel):
    """Numbers and anomalies of one import, written next to the catalogue."""

    tariff_version: str
    technical_version: str
    sha256: str
    positions: int
    positions_by_type: dict[str, int]
    positions_without_rules: list[str]
    rule_lines: int
    rules_by_kind: dict[str, int]
    rules_in_demo_by_kind: dict[str, int]
    parsed_share: float  # share of rule lines that match a known pattern
    other_lines: dict[str, int]  # unmatched lines, verbatim, with count
    limit_units: dict[str, int]
    targets_by_kind: dict[str, int]
    needs_interpretation: dict[str, int]  # rule text without scope prefix, with count
    scoped_rules: int  # distinct chapter and service-group rules
    scoped_rules_complete: int  # ... that are printed on every member position
    scoped_rules_incomplete: list[str]
    dangling_targets: list[str]
    dangling_group_members: list[str]
    parent_mismatches: dict[str, dict[str, list[str]]]  # see open question A-04
    malformed_predecessors: int
    flat_rate_version: str | None = None
    flat_rates: int = 0


def _registry(path: Path) -> dict:
    if not path.is_file():
        raise TariffImportError(f"Source registry not found: {path}")
    with path.open("rb") as handle:
        return tomllib.load(handle)


def load_sources(path: Path) -> dict[str, TariffSource]:
    entries = _registry(path).get("sources", {})
    return {version: TariffSource(version=version, **entry) for version, entry in entries.items()}


def load_flat_rate_sources(path: Path) -> dict[str, FlatRateSource]:
    entries = _registry(path).get("flat_rates", {})
    return {version: FlatRateSource(version=version, **entry) for version, entry in entries.items()}


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_checksum(path: Path, expected: str) -> None:
    actual = sha256_of(path)
    if actual != expected.lower():
        raise TariffImportError(
            f"SHA-256 mismatch for {path.name}: expected {expected}, got {actual}. Import stopped."
        )


def fetch_source(source: TariffSource | FlatRateSource, dest: Path, *, timeout: float = 60) -> Path:
    """Download the source file to ``dest`` unless a verified copy is already there."""
    if dest.is_file() and sha256_of(dest) == source.sha256.lower():
        return dest
    if not source.url.startswith("https://"):
        raise TariffImportError(f"Refusing to download from a non-HTTPS URL: {source.url}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    partial = dest.with_name(dest.name + ".part")
    request = urllib.request.Request(source.url, headers={"User-Agent": "tarifcheck-import"})
    try:
        with (
            urllib.request.urlopen(request, timeout=timeout) as response,
            partial.open("wb") as out,
        ):
            shutil.copyfileobj(response, out)
        verify_checksum(partial, source.sha256)
    except (OSError, TariffImportError) as error:
        partial.unlink(missing_ok=True)
        raise TariffImportError(f"Download of {source.url} failed: {error}") from error
    partial.replace(dest)
    return dest


# --- reading the workbook -------------------------------------------------------------


def _clean(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).replace(_EXCEL_CR, "").replace("\r\n", "\n").strip()
    return text or None


def _lines(value: object) -> list[str]:
    text = _clean(value)
    return [line.strip() for line in text.split("\n") if line.strip()] if text else []


def _header(value: object) -> str:
    return " ".join(str(value).split()) if value is not None else ""


type Row = dict[str, object]


def _read_table(
    workbook, sheet: str, key_column: str, version_re: re.Pattern[str] = _VERSION_RE
) -> tuple[list[Row], str | None]:
    """Rows of a sheet as dicts keyed by header name, plus the version printed above."""
    if sheet not in workbook.sheetnames:
        raise TariffImportError(f"Sheet {sheet!r} is missing in the source file.")
    header: list[str] | None = None
    version: str | None = None
    rows: list[Row] = []
    for row in workbook[sheet].iter_rows(values_only=True):
        if header is None:
            names = [_header(cell) for cell in row]
            if key_column in names:
                header = names
                continue
            for cell in row:
                if isinstance(cell, str) and (match := version_re.fullmatch(cell.strip())):
                    version = match[match.lastindex or 0]
        elif any(cell is not None for cell in row):
            rows.append({name: cell for name, cell in zip(header, row, strict=False) if name})
    if header is None:
        raise TariffImportError(f"Column {key_column!r} not found in sheet {sheet!r}.")
    return rows, version


def _read_dates(workbook) -> tuple[str | None, str | None]:
    """ "Gültig ab" and "Export vom" from the contents sheet, as ISO dates."""
    if SHEET_CONTENTS not in workbook.sheetnames:
        return None, None
    cells = [c for row in workbook[SHEET_CONTENTS].iter_rows(values_only=True) for c in row if c]

    def after(label: str) -> str | None:
        for cell, following in itertools.pairwise(cells):
            if isinstance(cell, str) and cell.strip().startswith(label):
                if isinstance(following, datetime):
                    return following.date().isoformat()
                if isinstance(following, date):
                    return following.isoformat()
        return None

    return after("Gültig ab"), after("Export vom")


def _number(value: object, kind: type, code: str, column: str):
    if value is None:
        return None
    try:
        return kind(value)
    except (TypeError, ValueError) as error:
        raise TariffImportError(f"{code}: {column} is not a number: {value!r}") from error


# --- building the catalogue -----------------------------------------------------------


def _predecessors(value: object) -> tuple[str, ...]:
    """TARMED codes (NN.NNNN) of the predecessor positions.

    Where a cell holds a single code, the source file stores it as a number
    (00.0060 became 0.006). The fixed code format makes this reversible.
    """
    if isinstance(value, int | float):
        return (f"{value:07.4f}",)
    return tuple(_lines(value))


def _position(row: Row) -> Position:
    code = _clean(row[COL_CODE])
    if not code or not _POSITION_CODE_RE.fullmatch(code):
        raise TariffImportError(f"Unexpected position code in {SHEET_POSITIONS}: {code!r}")
    rules = tuple(
        parse_rule_line(
            line,
            rule_id=f"{code}/{number}",
            position_code=code,
            source=RuleSource(sheet=SHEET_POSITIONS, column=COL_RULES, code=code, line=number),
        )
        for number, line in enumerate(_lines(row[COL_RULES]), start=1)
    )
    return Position(
        code=code,
        title=_clean(row[COL_TITLE]) or "",
        interpretation=_clean(row[COL_INTERPRETATION]),
        type=_clean(row[COL_TYPE]) or "",
        chapter=_clean(row[COL_CHAPTER]) or "",
        parents=tuple(line.split()[0] for line in _lines(row[COL_PARENT])),
        al=_number(row[COL_AL], float, code, COL_AL),
        ipl=_number(row[COL_IPL], float, code, COL_IPL),
        dignities=tuple(_lines(row[COL_DIGNITY])),
        mandatory_service=_clean(row[COL_MANDATORY]),
        predecessors=_predecessors(row[COL_PREDECESSOR]),
        sparte=_clean(row[COL_SPARTE]),
        time_lies=_number(row[COL_TIME_LIES], int, code, COL_TIME_LIES),
        time_room=_number(row[COL_TIME_ROOM], int, code, COL_TIME_ROOM),
        changeover_time=_number(row[COL_CHANGEOVER], int, code, COL_CHANGEOVER),
        iak=_clean(row[COL_IAK]),
        rules=rules,
    )


def _chapters(rows: list[Row], positions: list[Position]) -> dict[str, Group]:
    """Chapters are hierarchical by prefix: A > AA > AA.00."""
    chapters = {}
    for row in rows:
        chapter_id = _clean(row[COL_CHAPTER_ID])
        if chapter_id:
            codes = tuple(p.code for p in positions if p.chapter.startswith(chapter_id))
            chapters[chapter_id] = Group(title=_clean(row.get(COL_TITLE)) or "", codes=codes)
    return chapters


def _service_groups(
    rows: list[Row], chapters: dict[str, Group], known_codes: set[str]
) -> tuple[dict[str, Group], list[str]]:
    """Service groups list position codes and, in places, whole chapters."""
    groups, dangling = {}, []
    for row in rows:
        group_id = _clean(row[COL_GROUP_ID])
        if not group_id:
            continue
        codes: list[str] = []
        for line in _lines(row.get(COL_CODE)):
            member = line.split()[0]
            if member in known_codes:
                codes.append(member)
            elif member in chapters:
                codes.extend(chapters[member].codes)
            else:
                dangling.append(f"{group_id}: {member}")
        title = next((_clean(row[name]) for name in COL_GROUP_TITLES if row.get(name)), None)
        groups[group_id] = Group(title=title or "", codes=tuple(dict.fromkeys(codes)))
    return groups, dangling


def build_catalog(workbook_path: Path, source: TariffSource) -> tuple[Catalog, ImportReport]:
    """Read the OAAT workbook and build the catalogue. Does not verify the checksum."""
    workbook = load_workbook(workbook_path, read_only=True, data_only=True)
    try:
        position_rows, technical_version = _read_table(workbook, SHEET_POSITIONS, COL_CODE)
        chapter_rows, _ = _read_table(workbook, SHEET_CHAPTERS, COL_CHAPTER_ID)
        group_rows, _ = _read_table(workbook, SHEET_SERVICE_GROUPS, COL_GROUP_ID)
        gi_rows, _ = _read_table(workbook, SHEET_GENERAL_INTERPRETATIONS, COL_GI_ID)
        valid_from, export_date = _read_dates(workbook)
    finally:
        workbook.close()

    if technical_version != source.technical_version:
        raise TariffImportError(
            f"Technical version mismatch: the file says {technical_version!r}, "
            f"the registry expects {source.technical_version!r}. Import stopped."
        )
    missing = [column for column in POSITION_COLUMNS if column not in position_rows[0]]
    if missing:
        raise TariffImportError(f"Columns missing in {SHEET_POSITIONS}: {', '.join(missing)}")

    positions = [_position(row) for row in position_rows]
    codes = [position.code for position in positions]
    if len(set(codes)) != len(codes):
        duplicates = sorted(code for code, count in Counter(codes).items() if count > 1)
        raise TariffImportError(f"Duplicate position codes: {', '.join(duplicates)}")

    chapters = _chapters(chapter_rows, positions)
    service_groups, dangling_members = _service_groups(group_rows, chapters, set(codes))
    general_interpretations = {
        str(row[COL_GI_ID]): GeneralInterpretation(
            title=_clean(row.get(COL_TITLE)) or "", text=_clean(row.get(COL_INTERPRETATION)) or ""
        )
        for row in gi_rows
        if row.get(COL_GI_ID) is not None
    }
    catalog = Catalog(
        meta=CatalogMeta(
            tariff_version=source.version,
            technical_version=technical_version,
            source_file=source.file,
            source_url=source.url,
            sha256=source.sha256.lower(),
            valid_from=valid_from,
            export_date=export_date,
        ),
        positions=tuple(positions),
        chapters=chapters,
        service_groups=service_groups,
        general_interpretations=general_interpretations,
    )
    return catalog, _report(catalog, dangling_members)


def build_flat_rates(workbook_path: Path, source: FlatRateSource) -> FlatRateCatalog:
    """Read codes and titles of the flat-rate catalogue. Does not verify the checksum."""
    workbook = load_workbook(workbook_path, read_only=True, data_only=True)
    try:
        rows, printed_version = _read_table(
            workbook, SHEET_FLAT_RATES, COL_FLAT_RATE_CODE, _FLAT_RATE_VERSION_RE
        )
    finally:
        workbook.close()
    if printed_version != source.printed_version:
        raise TariffImportError(
            f"Flat-rate version mismatch: the file says {printed_version!r}, "
            f"the registry expects {source.printed_version!r}. Import stopped."
        )

    flat_rates: list[FlatRate] = []
    chapter: str | None = None
    for row in rows:
        code, title = _clean(row.get(COL_FLAT_RATE_CODE)), _clean(row.get(COL_FLAT_RATE_TITLE))
        if code is None:
            continue
        if _FLAT_RATE_CODE_RE.fullmatch(code):
            flat_rates.append(FlatRate(code=code, title=title or "", chapter=chapter))
        elif title is None:
            chapter = code  # a heading such as "Cap01: Nervensystem"
        elif not _FLAT_RATE_SKIP_RE.fullmatch(code):
            raise TariffImportError(f"Unexpected flat-rate code in {SHEET_FLAT_RATES}: {code!r}")
    codes = [flat_rate.code for flat_rate in flat_rates]
    if not codes or len(set(codes)) != len(codes):
        raise TariffImportError(f"No or duplicate flat-rate codes in {SHEET_FLAT_RATES}.")
    return FlatRateCatalog(
        meta=FlatRateMeta(
            version=printed_version,
            source_file=source.file,
            source_url=source.url,
            sha256=source.sha256.lower(),
        ),
        flat_rates=tuple(flat_rates),
    )


def _body(rule: Rule) -> str:
    return split_scope(rule.raw)[1]


def _report(catalog: Catalog, dangling_members: list[str]) -> ImportReport:
    rules = [rule for position in catalog.positions for rule in position.rules]
    other = [rule for rule in rules if rule.kind is RuleKind.OTHER]

    # A chapter or service-group rule must be printed on every member position.
    carriers: dict[tuple[Ref, str], set[str]] = {}
    for rule in rules:
        if rule.scope.kind is not RefKind.POSITION:
            carriers.setdefault((rule.scope, _body(rule)), set()).add(rule.source.code)
    incomplete = sorted(
        f"{scope.ref}: {body} ({len(have)} of {len(catalog.resolve(scope))} positions)"
        for (scope, body), have in carriers.items()
        if have != catalog.resolve(scope)
    )

    dangling = sorted(
        {
            f"{rule.id}: {target.ref}"
            for rule in rules
            for target in rule.targets
            if not catalog.resolve(target)
        }
    )
    parent_mismatches = {}
    for position in catalog.positions:
        supplement_to = {
            target.ref
            for rule in position.rules
            if rule.kind is RuleKind.SUPPLEMENT_TO
            for target in rule.targets
        }
        if set(position.parents) != supplement_to:
            parent_mismatches[position.code] = {
                "parent_column": sorted(set(position.parents)),
                "supplement_to_rules": sorted(supplement_to),
            }

    def count(values) -> dict[str, int]:
        return dict(sorted(Counter(values).items()))

    return ImportReport(
        tariff_version=catalog.meta.tariff_version,
        technical_version=catalog.meta.technical_version,
        sha256=catalog.meta.sha256,
        positions=len(catalog.positions),
        positions_by_type=count(position.type for position in catalog.positions),
        positions_without_rules=[p.code for p in catalog.positions if not p.rules],
        rule_lines=len(rules),
        rules_by_kind=count(rule.kind.value for rule in rules),
        rules_in_demo_by_kind=count(rule.kind.value for rule in rules if rule.in_demo),
        parsed_share=round(1 - len(other) / len(rules), 4) if rules else 1.0,
        other_lines=count(rule.raw for rule in other),
        limit_units=count(re.sub(r"\d+", "N", rule.limit.per) for rule in rules if rule.limit),
        targets_by_kind=count(target.kind.value for rule in rules for target in rule.targets),
        needs_interpretation=count(_body(rule) for rule in rules if rule.needs_interpretation),
        scoped_rules=len(carriers),
        scoped_rules_complete=len(carriers) - len(incomplete),
        scoped_rules_incomplete=incomplete,
        dangling_targets=dangling,
        dangling_group_members=sorted(dangling_members),
        parent_mismatches=parent_mismatches,
        malformed_predecessors=sum(
            not _TARMED_CODE_RE.fullmatch(code)
            for position in catalog.positions
            for code in position.predecessors
        ),
    )


# --- running the import ---------------------------------------------------------------


def _write_atomic(path: Path, text: str) -> None:
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def _local_copy(source: TariffSource | FlatRateSource, out_dir: Path, file: Path | None) -> Path:
    """The verified source file: a given copy, or the download into ``out_dir/source``."""
    if file is None:
        path = fetch_source(source, out_dir / "source" / source.file)
    elif file.is_file():
        path = file
    else:
        raise TariffImportError(f"File not found: {file}")
    verify_checksum(path, source.sha256)
    return path


def run_import(
    version: str,
    *,
    data_dir: Path = DEFAULT_DATA_DIR,
    sources_path: Path | None = None,
    file: Path | None = None,
    flat_rates_file: Path | None = None,
) -> ImportReport:
    """Import one tariff version into ``data_dir/<technical version>/``.

    Nothing is written unless every file of the version passes its checks.
    """
    registry = sources_path or data_dir / SOURCES_FILENAME
    sources = load_sources(registry)
    if version not in sources:
        known = ", ".join(sorted(sources)) or "none"
        raise TariffImportError(f"Unknown tariff version {version!r}. Known versions: {known}")
    source = sources[version]
    out_dir = data_dir / source.technical_version

    flat_rates = None
    if source.flat_rates is not None:
        flat_rate_sources = load_flat_rate_sources(registry)
        if source.flat_rates not in flat_rate_sources:
            raise TariffImportError(f"Unknown flat-rate catalogue {source.flat_rates!r}.")
        flat_rate_source = flat_rate_sources[source.flat_rates]

    catalog, report = build_catalog(_local_copy(source, out_dir, file), source)
    if source.flat_rates is not None:
        flat_rates = build_flat_rates(
            _local_copy(flat_rate_source, out_dir, flat_rates_file), flat_rate_source
        )
        overlap = sorted(fr.code for fr in flat_rates.flat_rates if catalog.has_code(fr.code))
        if overlap:
            raise TariffImportError(f"Codes in both tariffs: {', '.join(overlap)}")
        report = report.model_copy(
            update={
                "flat_rate_version": flat_rates.meta.version,
                "flat_rates": len(flat_rates.flat_rates),
            }
        )

    out_dir.mkdir(parents=True, exist_ok=True)
    _write_atomic(out_dir / CATALOG_FILENAME, dump_catalog(catalog))
    if flat_rates is not None:
        _write_atomic(out_dir / FLAT_RATES_FILENAME, dump_catalog(flat_rates))
    _write_atomic(out_dir / REPORT_FILENAME, report.model_dump_json(indent=1) + "\n")
    return report


def _summary(report: ImportReport, out_dir: Path) -> str:
    kinds = ", ".join(f"{kind} {n}" for kind, n in report.rules_by_kind.items())
    types = ", ".join(f"{kind} {n}" for kind, n in report.positions_by_type.items())
    return "\n".join(
        [
            f"TARDOC {report.technical_version}, SHA-256 verified: {report.sha256}",
            f"Positions: {report.positions} ({types})",
            f"Rule lines: {report.rule_lines}, parsed {report.parsed_share:.1%} ({kinds})",
            f"In demo scope: {sum(report.rules_in_demo_by_kind.values())} rule lines",
            f"Chapter and service-group rules on all member positions: "
            f"{report.scoped_rules_complete} of {report.scoped_rules}",
            f"Dangling targets: {len(report.dangling_targets)}, "
            f"dangling group members: {len(report.dangling_group_members)}",
            f"Needs interpretation (A-03): {sum(report.needs_interpretation.values())} rule lines, "
            f"parent mismatches (A-04): {len(report.parent_mismatches)}",
            *(
                [f"Flat rates {report.flat_rate_version}: {report.flat_rates} codes"]
                if report.flat_rate_version
                else []
            ),
            f"Written: {out_dir / CATALOG_FILENAME}, {out_dir / REPORT_FILENAME}",
        ]
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m tarifcheck.tariff_import",
        description="Download the TARDOC catalogue (OAAT, Annex A2), verify it and convert it.",
    )
    parser.add_argument("--version", required=True, help="tariff version in the registry")
    parser.add_argument("--file", type=Path, help="use an already downloaded copy (still verified)")
    parser.add_argument(
        "--flat-rates-file", type=Path, help="downloaded copy of the flat-rate catalogue"
    )
    parser.add_argument(
        "--data-dir", type=Path, default=DEFAULT_DATA_DIR, help="default: %(default)s"
    )
    args = parser.parse_args(argv)
    try:
        report = run_import(
            args.version,
            data_dir=args.data_dir,
            file=args.file,
            flat_rates_file=args.flat_rates_file,
        )
    except TariffImportError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(_summary(report, args.data_dir / report.technical_version))
    return 0


if __name__ == "__main__":
    sys.exit(main())
