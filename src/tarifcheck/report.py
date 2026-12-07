"""Comparison report: the keyword baseline next to the Claude runs of one split.

Built from the result files that ``eval`` writes (``evals/results/<run>.json``), so it
needs neither the catalogue nor an API key and gives the same file for the same inputs.
"""

import json
from pathlib import Path

from tarifcheck.evaluate import DEFAULT_RESULTS_DIR, EvalResult, GoldError

MODES = ("baseline", "claude")  # runs of the documentation check, baseline first


def load_runs(split: str, results_dir: Path = DEFAULT_RESULTS_DIR) -> list[EvalResult]:
    """The documentation runs of a split: the baseline first, then by system name."""
    runs = []
    for path in sorted(results_dir.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("mode") not in MODES:
            continue  # raw findings (a list per case) and rule runs
        data.pop("passed", None)
        run = EvalResult.model_validate(data)
        if run.split == split:
            runs.append(run)
    if not runs:
        raise GoldError(f"No eval results for split {split!r} in {results_dir}. Run eval first.")
    if len({run.catalog_version for run in runs}) > 1 or len({run.cases for run in runs}) > 1:
        raise GoldError(f"The runs of split {split!r} differ in catalogue or number of cases.")
    return sorted(runs, key=lambda run: (MODES.index(run.mode), run.system or ""))


def _ratio(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.2f}"


def _table(header: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join("---" for _ in header) + " |"]
    return lines + ["| " + " | ".join(row) + " |" for row in rows]


def render_comparison(runs: list[EvalResult]) -> str:
    first = runs[0]
    systems = [run.system or run.mode for run in runs]
    lines = [
        f"# Comparison: split `{first.split}`, catalogue {first.catalog_version}",
        "",
        f"- Cases: {first.cases}",
        "- Matching: (case, finding type, code)",
        "- Each cell: precision / recall (correct of expected, false positives)",
        "",
        "## Precision and recall per finding type",
        "",
    ]
    kinds = list(first.by_type)
    rows = []
    for kind in [*kinds, None]:
        row = [f"`{kind}`" if kind else "**all**"]
        for run in runs:
            m = run.by_type[kind] if kind else run.total
            row.append(
                f"{_ratio(m.precision)} / {_ratio(m.recall)} "
                f"({m.true_positives} of {m.true_positives + m.missed}, {m.false_positives} FP)"
            )
        rows.append(row)
    lines += _table(["Finding type", *systems], rows)

    lines += ["", "## Target", ""]
    rows = []
    for run, system in zip(runs, systems, strict=True):
        target = run.thresholds.describe() if run.thresholds else "none, reference run"
        result = ("met" if run.passed else "not met") if run.thresholds else "n/a"
        rows.append([system, target, result])
    lines += _table(["System", "Target", "Result"], rows)

    lines += [
        "",
        "## Recall per difficulty",
        "",
        "Each cell: recall (correct of expected), FP.",
        "",
    ]
    rows = []
    for name, reference in first.by_difficulty.items():
        row = [f"`{name}`", str(reference.cases)]
        for run in runs:
            m = run.by_difficulty[name]
            row.append(f"{_ratio(m.recall)} ({m.correct} of {m.expected}), {m.false_positives} FP")
        rows.append(row)
    lines += _table(["Difficulty", "Cases", *systems], rows)

    lines += ["", "## Guardrails and failed cases", ""]
    rows = []
    for run, system in zip(runs, systems, strict=True):
        dropped = ", ".join(f"`{k}` {v}" for k, v in run.dropped.items()) or "none"
        rows.append([system, dropped, str(len(run.failed_cases))])
    lines += _table(["System", "Findings dropped by the guardrails", "Failed cases"], rows)

    with_usage = [(run, system) for run, system in zip(runs, systems, strict=True) if run.usage]
    if with_usage:
        lines += ["", "## Tokens and response time per case", ""]
        rows = []
        for run, system in with_usage:
            usage = run.usage
            cached = usage.get("cache_read_input_tokens", 0)
            written = usage.get("cache_creation_input_tokens", 0)
            fresh = usage.get("input_tokens", 0)
            total_input = cached + written + fresh
            rows.append(
                [
                    system,
                    str(round(total_input / run.cases)),
                    f"{cached / total_input:.0%}" if total_input else "n/a",
                    str(round(usage.get("output_tokens", 0) / run.cases)),
                    f"{run.seconds['median']:.1f}" if run.seconds else "n/a",
                    f"{run.seconds['max']:.1f}" if run.seconds else "n/a",
                ]
            )
        headers = ["System", "Input tokens", "Read from cache", "Output tokens"]
        lines += ["Seconds are wall-clock time per case; n/a: the run was not timed.", ""]
        lines += _table([*headers, "Seconds (median)", "Seconds (max)"], rows)
    return "\n".join(lines) + "\n"


def write_comparison(split: str, results_dir: Path = DEFAULT_RESULTS_DIR) -> Path:
    runs = load_runs(split, results_dir)
    path = results_dir / f"comparison_{runs[0].catalog_version}_{split}.md"
    path.write_text(render_comparison(runs), encoding="utf-8")
    return path
