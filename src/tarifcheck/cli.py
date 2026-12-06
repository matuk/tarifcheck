"""Command line of tarifcheck.

python -m tarifcheck check data/cases/<case>.json
python -m tarifcheck eval --mode rules
"""

import argparse
import json
import os
import sys
from pathlib import Path

from tarifcheck.cases import DEFAULT_CASES_DIR, load_case, load_cases
from tarifcheck.catalog import (
    DEFAULT_DATA_DIR,
    Catalog,
    FlatRateCatalog,
    load_catalog,
    load_flat_rates,
)
from tarifcheck.evaluate import (
    DEFAULT_GOLD_PATH,
    DEFAULT_RESULTS_DIR,
    GoldError,
    evaluate,
    load_gold,
    write_results,
)
from tarifcheck.findings import RULE_FINDING_TYPES
from tarifcheck.rules import check_case
from tarifcheck.tariff_import import SOURCES_FILENAME, TariffImportError, load_sources

ENV_TARIFF_VERSION = "TARIFCHECK_TARIFF_VERSION"
MODE_RULES = "rules"


class CliError(Exception):
    pass


def _load_tariff(version: str | None, data_dir: Path) -> tuple[Catalog, FlatRateCatalog | None]:
    """The catalogue of a tariff version. Without a version, the registry must hold one."""
    sources = load_sources(data_dir / SOURCES_FILENAME)
    version = version or os.environ.get(ENV_TARIFF_VERSION)
    if version is None:
        if len(sources) != 1:
            raise CliError(f"Several tariff versions are known, pick one: {', '.join(sources)}")
        version = next(iter(sources))
    if version not in sources:
        raise CliError(f"Unknown tariff version {version!r}. Known: {', '.join(sources)}")
    technical_version = sources[version].technical_version
    return load_catalog(technical_version, data_dir), load_flat_rates(technical_version, data_dir)


def _check(args: argparse.Namespace) -> int:
    catalog, flat_rates = _load_tariff(args.tariff_version, args.data_dir)
    findings = check_case(load_case(args.case), catalog, flat_rates)
    dump = [finding.model_dump(mode="json") for finding in findings]
    print(json.dumps(dump, ensure_ascii=False, indent=1))
    return 0


def _eval(args: argparse.Namespace) -> int:
    catalog, flat_rates = _load_tariff(args.tariff_version, args.data_dir)
    cases = load_cases(args.cases)
    gold = load_gold(args.gold)
    cases = [case for case in cases if case.id in gold.cases or not args.labelled_only]
    findings = {case.id: check_case(case, catalog, flat_rates) for case in cases}
    result = evaluate(
        cases,
        gold,
        findings,
        mode=args.mode,
        types=RULE_FINDING_TYPES,
        catalog_version=catalog.meta.technical_version,
        gold_path=args.gold,
    )
    report = write_results(result, findings, args.out)
    total = result.total
    print(
        f"{result.cases} cases, precision {total.precision}, recall {total.recall}, "
        f"{len(result.errors)} cases with deviations, uncovered types: {result.uncovered or 'none'}"
    )
    print(f"{'PASSED' if result.passed else 'FAILED'}. Report: {report}")
    return 0 if result.passed else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tarifcheck")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR, help=argparse.SUPPRESS)
    parser.add_argument(
        "--tariff-version",
        help=f"tariff version in the registry (default: ${ENV_TARIFF_VERSION} or the only one)",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    check = commands.add_parser("check", help="rule check of one case, findings as JSON")
    check.add_argument("case", type=Path, help="case file")
    check.set_defaults(run=_check)

    evaluation = commands.add_parser("eval", help="compare findings with the gold labels")
    evaluation.add_argument("--mode", choices=[MODE_RULES], required=True)
    evaluation.add_argument("--cases", type=Path, default=DEFAULT_CASES_DIR)
    evaluation.add_argument("--gold", type=Path, default=DEFAULT_GOLD_PATH)
    evaluation.add_argument("--out", type=Path, default=DEFAULT_RESULTS_DIR)
    evaluation.add_argument(
        "--labelled-only", action="store_true", help="skip cases that have no gold labels yet"
    )
    evaluation.set_defaults(run=_eval)

    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except (CliError, GoldError, TariffImportError, FileNotFoundError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
