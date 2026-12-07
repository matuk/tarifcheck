"""Command line of tarifcheck.

python -m tarifcheck check data/cases/<case>.json [--with-claude]
TARIFCHECK_SOURCE=sap_mock python -m tarifcheck check <case id>   # read through the MCP mock
python -m tarifcheck eval --mode rules
python -m tarifcheck eval --mode baseline --split dev    # keyword baseline, offline
python -m tarifcheck eval --mode claude --split dev      # live calls, needs credentials
python -m tarifcheck report --split dev                  # baseline next to the Claude runs
python -m tarifcheck queue [--with-claude]               # findings for the review app
"""

import argparse
import json
import os
import statistics
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

from tarifcheck.baseline import BASELINE_NAME, BASELINE_VERSION, check_case_with_baseline
from tarifcheck.cases import DEFAULT_CASES_DIR, load_case, load_cases
from tarifcheck.catalog import (
    DEFAULT_DATA_DIR,
    Catalog,
    FlatRateCatalog,
    load_catalog,
    load_flat_rates,
)
from tarifcheck.claude_checker import (
    DEFAULT_MODEL,
    DEFAULT_PROMPT_VERSION,
    DEFAULT_PROMPTS_DIR,
    ENV_MODEL,
    CheckerError,
    check_case_with_claude,
    load_prompt,
)
from tarifcheck.evaluate import (
    DEFAULT_GOLD_PATH,
    DEFAULT_RESULTS_DIR,
    DEFAULT_SPLITS_PATH,
    DOC_THRESHOLDS,
    GoldError,
    evaluate,
    load_gold,
    load_split,
    write_results,
)
from tarifcheck.findings import DOC_FINDING_TYPES, RULE_FINDING_TYPES, Finding
from tarifcheck.pipeline import run_case
from tarifcheck.report import write_comparison
from tarifcheck.review import (
    DEFAULT_AUDIT_PATH,
    DEFAULT_QUEUE_PATH,
    AuditLog,
    DocCheck,
    build_queue,
    load_review_cases,
    save_queue,
)
from tarifcheck.rules import check_case
from tarifcheck.sources import (
    ENV_SOURCE,
    SOURCE_FILE,
    SourceError,
    case_source,
    check_tariff_version,
    source_name,
)
from tarifcheck.tariff_import import SOURCES_FILENAME, TariffImportError, load_sources

ENV_TARIFF_VERSION = "TARIFCHECK_TARIFF_VERSION"
MODE_RULES = "rules"
MODE_CLAUDE = "claude"
MODE_BASELINE = "baseline"


_clock = time.perf_counter  # replaced in tests


class CliError(Exception):
    pass


def load_tariff(version: str | None, data_dir: Path) -> tuple[Catalog, FlatRateCatalog | None]:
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


def _make_client() -> Any:
    """The Anthropic client. Credentials come from the environment, never from the repo."""
    import anthropic

    return anthropic.Anthropic()


def _model() -> str:
    return os.environ.get(ENV_MODEL) or DEFAULT_MODEL


def _case_to_check(args: argparse.Namespace, catalog: Catalog):
    """With files the argument is a case file; with another source it is a case ID."""
    if source_name() == SOURCE_FILE:
        return load_case(args.case)
    source = case_source(args.cases, args.data_dir)
    case = source.get(str(args.case))
    check_tariff_version(source, catalog.meta.technical_version)
    return case


def _check(args: argparse.Namespace) -> int:
    catalog, flat_rates = load_tariff(args.tariff_version, args.data_dir)
    doc_checker = None
    if args.with_claude:
        client, prompt = _make_client(), load_prompt(args.prompt_version, args.prompts)

        def doc_checker(case):
            result = check_case_with_claude(
                case, catalog, client=client, prompt=prompt, model=_model()
            )
            return result.findings

    findings = run_case(_case_to_check(args, catalog), catalog, flat_rates, doc_checker)
    dump = [finding.model_dump(mode="json") for finding in findings]
    print(json.dumps(dump, ensure_ascii=False, indent=1))
    return 0


def _split_cases(args: argparse.Namespace):
    if not args.split:
        raise CliError(f"--mode {args.mode} needs --split dev or --split test")
    wanted = load_split(args.split, args.splits)
    by_id = {case.id: case for case in load_cases(args.cases)}
    if absent := [case_id for case_id in wanted if case_id not in by_id]:
        raise CliError(f"Split {args.split!r} names cases that do not exist: {absent}")
    return [by_id[case_id] for case_id in wanted]


def _eval_baseline(args: argparse.Namespace) -> int:
    """Keyword baseline on one split: offline, deterministic, a reference without a target."""
    catalog, _ = load_tariff(args.tariff_version, args.data_dir)
    cases = _split_cases(args)
    findings: dict[str, list[Finding]] = {}
    dropped: Counter[str] = Counter()
    for case in cases:
        result = check_case_with_baseline(case, catalog)
        findings[case.id] = result.findings
        dropped.update(result.drops)
    system = f"{BASELINE_NAME} {BASELINE_VERSION}"
    result = evaluate(
        cases,
        load_gold(args.gold),
        findings,
        mode=args.mode,
        types=DOC_FINDING_TYPES,
        catalog_version=catalog.meta.technical_version,
        gold_path=args.gold,
        thresholds=None,
        subset=True,
        every_case_exercises_every_type=True,
        system=system,
        split=args.split,
        label=f"baseline_{BASELINE_VERSION}_{args.split}",
        details={"Split": f"`{args.split}` (`{args.splits}`)", "System": f"`{system}`"},
        dropped=dropped,
    )
    return _report(result, findings, args.out)


def _eval_claude(args: argparse.Namespace) -> int:
    """Documentation check on one split. One live request per case, in sequence, so that
    every request after the first reads the catalogue from the prompt cache."""
    catalog, _ = load_tariff(args.tariff_version, args.data_dir)
    gold = load_gold(args.gold)
    cases = _split_cases(args)
    prompt = load_prompt(args.prompt_version, args.prompts)
    client, model = _make_client(), _model()

    findings: dict[str, list[Finding]] = {}
    dropped: Counter[str] = Counter()
    usage: Counter[str] = Counter()
    failed: dict[str, str] = {}
    models: set[str] = set()
    durations: list[float] = []
    for case in cases:
        started = _clock()
        try:
            result = check_case_with_claude(
                case, catalog, client=client, prompt=prompt, model=model
            )
        except CheckerError as error:
            failed[case.id] = str(error)
            print(f"{case.id}: FAILED {error}", file=sys.stderr)
            continue
        durations.append(_clock() - started)
        findings[case.id] = result.findings
        dropped.update(result.drops)
        usage.update(result.usage)
        models.update(finding.model for finding in result.findings if finding.model)
        print(
            f"{case.id}: {len(result.findings)} findings, {sum(result.drops.values())} dropped, "
            f"{result.usage.get('cache_read_input_tokens', 0)} tokens from cache, "
            f"{durations[-1]:.1f} s",
            file=sys.stderr,
        )

    details = {
        "Split": f"`{args.split}` (`{args.splits}`)",
        "Model": f"`{model}`"
        + (f", answered by `{'`, `'.join(sorted(models))}`" if models - {model} else ""),
        "Prompt": f"`doc_check_{prompt.version}`",
        "Tokens": ", ".join(f"{name} {count}" for name, count in sorted(usage.items())) or "none",
    }
    # Wall-clock time of one request including guardrails, as a user of `check` waits for it.
    seconds = {}
    if durations:
        seconds = {
            "median": round(statistics.median(durations), 1),
            "max": round(max(durations), 1),
        }
        details["Seconds per case"] = f"median {seconds['median']}, max {seconds['max']}"
    result = evaluate(
        cases,
        gold,
        findings,
        mode=args.mode,
        types=DOC_FINDING_TYPES,
        catalog_version=catalog.meta.technical_version,
        gold_path=args.gold,
        thresholds=DOC_THRESHOLDS,
        subset=True,
        every_case_exercises_every_type=True,
        system=f"{model} doc_check_{prompt.version}",
        split=args.split,
        usage=usage,
        seconds=seconds,
        label=f"claude_{model}_{prompt.version}_{args.split}",
        details=details,
        dropped=dropped,
        failed_cases=failed,
    )
    return _report(result, findings, args.out)


def _report(result, findings, out: Path) -> int:
    report = write_results(result, findings, out)
    total = result.total
    print(
        f"{result.cases} cases, precision {total.precision}, recall {total.recall}, "
        f"{len(result.errors)} cases with deviations, uncovered types: {result.uncovered or 'none'}"
    )
    print(f"{'PASSED' if result.passed else 'FAILED'}. Report: {report}")
    return 0 if result.passed else 1


def _eval(args: argparse.Namespace) -> int:
    if args.mode == MODE_CLAUDE:
        return _eval_claude(args)
    if args.mode == MODE_BASELINE:
        return _eval_baseline(args)
    catalog, flat_rates = load_tariff(args.tariff_version, args.data_dir)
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
    return _report(result, findings, args.out)


def _comparison(args: argparse.Namespace) -> int:
    print(f"Report: {write_comparison(args.split, args.out)}")
    return 0


def _queue(args: argparse.Namespace) -> int:
    """Check the cases and put the findings into the review queue and the audit log."""
    catalog, flat_rates = load_tariff(args.tariff_version, args.data_dir)
    cases = load_review_cases(
        args.cases, data_dir=args.data_dir, catalog_version=catalog.meta.technical_version
    )
    if args.case:
        unknown = sorted(set(args.case) - {case.id for case in cases})
        if unknown:
            raise CliError(f"Unknown cases: {unknown}")
        cases = [case for case in cases if case.id in args.case]
    doc_checker = doc_check = None
    if args.with_claude:
        client, prompt, model = (
            _make_client(),
            load_prompt(args.prompt_version, args.prompts),
            _model(),
        )
        doc_check = DocCheck(model=model, prompt_version=prompt.version)

        def doc_checker(case):
            return check_case_with_claude(case, catalog, client=client, prompt=prompt, model=model)

    queue = build_queue(cases, catalog, flat_rates, doc_checker=doc_checker, doc_check=doc_check)
    save_queue(queue, args.queue)
    logged = AuditLog(args.audit).record_queue(queue)
    findings = sum(len(entry.findings) for entry in queue.entries)
    failed = [entry.case_id for entry in queue.entries if entry.doc_check_error]
    checks = (
        f"rules and {doc_check.model} doc_check_{doc_check.prompt_version}"
        if doc_check
        else "rules only"
    )
    print(
        f"{len(queue.entries)} cases, {findings} findings ({checks}), {logged} new in the audit log"
    )
    if failed:
        print(f"Documentation check without a usable answer: {failed}")
    print(f"Source: {source_name()}. Queue: {args.queue}")
    return 0


def _add_prompt_arguments(command: argparse.ArgumentParser) -> None:
    command.add_argument("--prompt-version", default=DEFAULT_PROMPT_VERSION)
    command.add_argument(
        "--prompts", type=Path, default=DEFAULT_PROMPTS_DIR, help=argparse.SUPPRESS
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tarifcheck")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR, help=argparse.SUPPRESS)
    parser.add_argument(
        "--tariff-version",
        help=f"tariff version in the registry (default: ${ENV_TARIFF_VERSION} or the only one)",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    check = commands.add_parser("check", help="check of one case, findings as JSON")
    check.add_argument(
        "case", type=Path, help=f"case file, or a case ID when ${ENV_SOURCE} is not file"
    )
    check.add_argument("--cases", type=Path, default=DEFAULT_CASES_DIR, help=argparse.SUPPRESS)
    check.add_argument(
        "--with-claude",
        action="store_true",
        help=f"also run the documentation check (live call, model from ${ENV_MODEL})",
    )
    _add_prompt_arguments(check)
    check.set_defaults(run=_check)

    evaluation = commands.add_parser("eval", help="compare findings with the gold labels")
    modes = [MODE_RULES, MODE_BASELINE, MODE_CLAUDE]
    evaluation.add_argument("--mode", choices=modes, required=True)
    evaluation.add_argument("--split", help="dev or test; required for baseline and claude")
    evaluation.add_argument("--splits", type=Path, default=DEFAULT_SPLITS_PATH)
    _add_prompt_arguments(evaluation)
    evaluation.add_argument("--cases", type=Path, default=DEFAULT_CASES_DIR)
    evaluation.add_argument("--gold", type=Path, default=DEFAULT_GOLD_PATH)
    evaluation.add_argument("--out", type=Path, default=DEFAULT_RESULTS_DIR)
    evaluation.add_argument(
        "--labelled-only", action="store_true", help="skip cases that have no gold labels yet"
    )
    evaluation.set_defaults(run=_eval)

    comparison = commands.add_parser("report", help="compare the baseline with the Claude runs")
    comparison.add_argument("--split", required=True, help="dev or test")
    comparison.add_argument("--out", type=Path, default=DEFAULT_RESULTS_DIR)
    comparison.set_defaults(run=_comparison)

    queue = commands.add_parser("queue", help="check the cases and fill the review queue")
    queue.add_argument(
        "--with-claude", action="store_true", help="also run the documentation check (live calls)"
    )
    queue.add_argument("--case", action="append", help="only this case ID; may be repeated")
    _add_prompt_arguments(queue)
    queue.add_argument("--cases", type=Path, default=DEFAULT_CASES_DIR)
    queue.add_argument("--queue", type=Path, default=DEFAULT_QUEUE_PATH)
    queue.add_argument("--audit", type=Path, default=DEFAULT_AUDIT_PATH)
    queue.set_defaults(run=_queue)

    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except (
        CliError,
        GoldError,
        SourceError,
        TariffImportError,
        FileNotFoundError,
        ValueError,
    ) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except Exception as error:
        # Errors of the Anthropic SDK (credentials, network, API). The SDK is imported
        # only for a live call, so its error types are not named here.
        if type(error).__module__.partition(".")[0] != "anthropic":
            raise
        print(f"error: Claude API: {type(error).__name__}: {error}", file=sys.stderr)
        return 2
