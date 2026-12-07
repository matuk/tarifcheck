"""Compare findings with the gold labels: precision and recall per finding type.

Findings are matched on (case, type, code). The gold labels, one file per intent
(``evals/gold_INT-xx.json``), are written by a human and never changed by this code.
"""

import json
from collections import Counter
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from tarifcheck.cases import Case
from tarifcheck.findings import Finding, FindingType

DEFAULT_GOLD_PATH = Path("evals")  # directory with one gold_INT-xx.json per intent
GOLD_PATTERN = "gold_INT-*.json"
DEFAULT_SPLITS_PATH = Path("evals/splits.json")
DEFAULT_RESULTS_DIR = Path("evals/results")

type Key = tuple[str, str]  # (finding type, code)


class GoldError(Exception):
    """Cases and gold labels do not fit together."""


class GoldFinding(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    type: FindingType
    code: str
    note: str | None = None  # free text for the human reader, not compared


class Gold(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    catalog_version: str  # the gold labels hold for this catalogue version only
    cases: dict[str, tuple[GoldFinding, ...]]  # every evaluated case, clean ones with []


class TypeMetrics(BaseModel):
    true_positives: int = 0
    false_positives: int = 0
    missed: int = 0
    positive_cases: int = 0  # cases with an expected finding of this type
    negative_cases: int = 0  # cases that exercise the type and expect no finding

    @property
    def precision(self) -> float | None:
        reported = self.true_positives + self.false_positives
        return self.true_positives / reported if reported else None

    @property
    def recall(self) -> float | None:
        expected = self.true_positives + self.missed
        return self.true_positives / expected if expected else None


class Thresholds(BaseModel):
    """What a run has to reach, per finding type."""

    model_config = ConfigDict(frozen=True)

    precision: float = 1.0
    recall: float = 1.0
    require_coverage: bool = True  # a positive and a negative case per finding type

    def describe(self) -> str:
        text = f"precision >= {self.precision:.2f} and recall >= {self.recall:.2f} per finding type"
        return text + (", a positive and a negative case per type" if self.require_coverage else "")


RULE_THRESHOLDS = Thresholds()
DOC_THRESHOLDS = Thresholds(precision=0.85, recall=0.9)  # intents/INT-01.md


class DifficultyMetrics(BaseModel):
    """How the cases of one difficulty went (a case may carry several difficulties)."""

    cases: int = 0
    expected: int = 0
    correct: int = 0
    false_positives: int = 0

    @property
    def recall(self) -> float | None:
        return self.correct / self.expected if self.expected else None


class CaseError(BaseModel):
    case_id: str
    focus: str
    false_positives: list[Key]
    missed: list[Key]


class EvalResult(BaseModel):
    mode: str
    catalog_version: str
    gold_path: str
    cases: int
    by_type: dict[str, TypeMetrics]
    total: TypeMetrics
    errors: list[CaseError]
    findings_by_assumption: dict[str, int]
    uncovered: list[str]  # finding types without a positive and a negative case
    thresholds: Thresholds | None = RULE_THRESHOLDS  # None: a reference run without a target
    label: str | None = None  # file name of the report; default: mode and catalogue version
    details: dict[str, str] = {}  # split, model, prompt version, token usage
    system: str | None = None  # what produced the findings, for the comparison report
    split: str | None = None
    usage: dict[str, int] = {}  # token counts of all requests of the run
    seconds: dict[str, float] = {}  # response time per case of a live run: median, max
    by_difficulty: dict[str, DifficultyMetrics] = {}
    dropped: dict[str, int] = {}  # findings dropped by the guardrails, per reason
    failed_cases: dict[str, str] = {}  # cases without a usable answer of the model

    @property
    def passed(self) -> bool:
        """Every finding type reaches the thresholds and no case failed."""
        if self.failed_cases:
            return False
        if self.thresholds is None:
            return True
        if self.total.true_positives == 0:
            return False
        if self.thresholds.require_coverage and self.uncovered:
            return False
        for metrics in self.by_type.values():
            if metrics.false_positives and (metrics.precision or 0.0) < self.thresholds.precision:
                return False
            if metrics.missed and (metrics.recall or 0.0) < self.thresholds.recall:
                return False
        return True


def load_gold(path: Path = DEFAULT_GOLD_PATH) -> Gold:
    """Gold labels from one file, or from every ``gold_INT-xx.json`` of a directory."""
    files = sorted(path.glob(GOLD_PATTERN)) if path.is_dir() else [path]
    if not files or not all(file.is_file() for file in files):
        raise GoldError(f"No gold labels at {path}. They are written by a human.")
    parts = [Gold.model_validate_json(file.read_text(encoding="utf-8")) for file in files]
    versions = {part.catalog_version for part in parts}
    if len(versions) > 1:
        raise GoldError(f"The gold files in {path} name different catalogues: {sorted(versions)}")
    cases: dict[str, tuple[GoldFinding, ...]] = {}
    for file, part in zip(files, parts, strict=True):
        if repeated := sorted(set(cases) & set(part.cases)):
            raise GoldError(f"{file.name} labels cases again that another file labels: {repeated}")
        cases |= part.cases
    return Gold(catalog_version=versions.pop(), cases=cases)


def load_split(name: str, path: Path = DEFAULT_SPLITS_PATH) -> list[str]:
    """Case IDs of the ``dev`` or the ``test`` split."""
    if not path.is_file():
        raise GoldError(f"No splits at {path}")
    splits = json.loads(path.read_text(encoding="utf-8"))
    if name not in splits:
        raise GoldError(f"Unknown split {name!r}. Known: {', '.join(splits)}")
    return list(splits[name])


def evaluate(
    cases: list[Case],
    gold: Gold,
    findings: dict[str, list[Finding]],
    *,
    mode: str,
    types: tuple[FindingType, ...],
    catalog_version: str,
    gold_path: Path = DEFAULT_GOLD_PATH,
    thresholds: Thresholds | None = RULE_THRESHOLDS,
    subset: bool = False,
    system: str | None = None,
    split: str | None = None,
    usage: dict[str, int] | None = None,
    seconds: dict[str, float] | None = None,
    every_case_exercises_every_type: bool = False,
    label: str | None = None,
    details: dict[str, str] | None = None,
    dropped: dict[str, int] | None = None,
    failed_cases: dict[str, str] | None = None,
) -> EvalResult:
    """Score the findings of ``types`` for every case; each case needs a gold entry.

    ``subset``: the cases are a split, so gold labels of other cases are fine.
    ``every_case_exercises_every_type``: a case counts as a negative case for every type
    it expects no finding of (documentation check); otherwise ``case.rule_types`` decides.
    """
    if gold.catalog_version != catalog_version:
        raise GoldError(
            f"The gold labels are for catalogue {gold.catalog_version}, "
            f"the findings for {catalog_version}."
        )
    known = {case.id for case in cases}
    unlabelled = sorted(known - set(gold.cases))
    orphaned = [] if subset else sorted(set(gold.cases) - known)
    if unlabelled or orphaned:
        raise GoldError(
            f"Cases without gold labels: {unlabelled or 'none'}. "
            f"Gold labels without a case: {orphaned or 'none'}."
        )

    in_scope = {kind.value for kind in types}
    by_type = {kind.value: TypeMetrics() for kind in types}
    errors: list[CaseError] = []
    assumptions: Counter[str] = Counter()
    by_difficulty: dict[str, DifficultyMetrics] = {}
    for case in cases:
        expected = {(g.type.value, g.code) for g in gold.cases[case.id] if g.type in types}
        reported_findings = [f for f in findings.get(case.id, []) if f.type in types]
        reported = {finding.key for finding in reported_findings}
        for finding in reported_findings:
            assumptions.update(finding.assumptions)
        for kind, _ in expected & reported:
            by_type[kind].true_positives += 1
        for kind, _ in reported - expected:
            by_type[kind].false_positives += 1
        for kind, _ in expected - reported:
            by_type[kind].missed += 1
        for difficulty in case.difficulty:
            metrics = by_difficulty.setdefault(difficulty.value, DifficultyMetrics())
            metrics.cases += 1
            metrics.expected += len(expected)
            metrics.correct += len(expected & reported)
            metrics.false_positives += len(reported - expected)
        expected_types = {kind for kind, _ in expected}
        for kind in expected_types:
            by_type[kind].positive_cases += 1
        exercised = in_scope if every_case_exercises_every_type else set(case.rule_types)
        for kind in (exercised & in_scope) - expected_types:
            by_type[kind].negative_cases += 1
        if expected != reported:
            errors.append(
                CaseError(
                    case_id=case.id,
                    focus=case.focus,
                    false_positives=sorted(reported - expected),
                    missed=sorted(expected - reported),
                )
            )

    total = TypeMetrics(
        true_positives=sum(m.true_positives for m in by_type.values()),
        false_positives=sum(m.false_positives for m in by_type.values()),
        missed=sum(m.missed for m in by_type.values()),
        positive_cases=sum(1 for case in cases if _expects(gold, case, types)),
        negative_cases=sum(1 for case in cases if not _expects(gold, case, types)),
    )
    return EvalResult(
        mode=mode,
        catalog_version=catalog_version,
        gold_path=str(gold_path / GOLD_PATTERN if gold_path.is_dir() else gold_path),
        cases=len(cases),
        by_type=by_type,
        total=total,
        errors=errors,
        findings_by_assumption=dict(sorted(assumptions.items())),
        uncovered=[k for k, m in by_type.items() if not (m.positive_cases and m.negative_cases)],
        thresholds=thresholds,
        system=system,
        split=split,
        usage=dict(sorted((usage or {}).items())),
        seconds=dict(sorted((seconds or {}).items())),
        by_difficulty=dict(sorted(by_difficulty.items())),
        label=label,
        details=details or {},
        dropped=dict(sorted((dropped or {}).items())),
        failed_cases=dict(sorted((failed_cases or {}).items())),
    )


def _expects(gold: Gold, case: Case, types: tuple[FindingType, ...]) -> bool:
    return any(expected.type in types for expected in gold.cases[case.id])


def _ratio(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.2f}"


def render_report(result: EvalResult) -> str:
    """Markdown report. Deterministic: no timestamp, so that a re-run gives the same file."""
    lines = [
        f"# Eval report: mode `{result.mode}`, catalogue {result.catalog_version}",
        "",
        f"- Cases: {result.cases} ({result.total.positive_cases} with expected findings, "
        f"{result.total.negative_cases} clean)",
        f"- Gold labels: `{result.gold_path}`",
        "- Matching: (case, finding type, code)",
        f"- Precision {_ratio(result.total.precision)}, recall {_ratio(result.total.recall)} "
        f"({result.total.true_positives} correct, {result.total.false_positives} false positives, "
        f"{result.total.missed} missed)",
        f"- Result: {'PASSED' if result.passed else 'FAILED'} "
        f"(target: {result.thresholds.describe() if result.thresholds else 'none, reference run'})",
        *[f"- {name}: {value}" for name, value in result.details.items()],
        "",
        "| Finding type | Precision | Recall | Correct | False positives | Missed "
        "| Positive cases | Negative cases |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for kind, m in result.by_type.items():
        lines.append(
            f"| `{kind}` | {_ratio(m.precision)} | {_ratio(m.recall)} | {m.true_positives} "
            f"| {m.false_positives} | {m.missed} | {m.positive_cases} | {m.negative_cases} |"
        )
    if result.details:  # documentation check
        lines += ["", "## Findings dropped by the guardrails", ""]
        if result.dropped:
            lines += ["| Reason | Findings |", "| --- | --- |"]
            lines += [f"| `{reason}` | {count} |" for reason, count in result.dropped.items()]
        else:
            lines.append("None. Every reported code is in the catalogue, every quote is verbatim.")
        lines += ["", "## Cases without a usable answer", ""]
        lines += [f"- **{c}**: {why}" for c, why in result.failed_cases.items()] or ["None."]
    lines += ["", "## Findings that depend on an assumption", ""]
    if result.findings_by_assumption:
        lines += ["| Assumption (docs/open_questions.md) | Findings |", "| --- | --- |"]
        lines += [f"| {name} | {count} |" for name, count in result.findings_by_assumption.items()]
    else:
        lines.append("None.")
    if result.by_difficulty:
        lines += ["", "## Recall per difficulty", ""]
        lines += ["| Difficulty | Cases | Expected | Correct | Recall | False positives |"]
        lines += ["| --- | --- | --- | --- | --- | --- |"]
        lines += [
            f"| `{name}` | {m.cases} | {m.expected} | {m.correct} | {_ratio(m.recall)} "
            f"| {m.false_positives} |"
            for name, m in result.by_difficulty.items()
        ]
    lines += ["", "## Error analysis per case", ""]
    if result.errors:
        for error in result.errors:
            lines.append(f"- **{error.case_id}** ({error.focus})")
            lines += [f"  - false positive: `{k}` on `{c}`" for k, c in error.false_positives]
            lines += [f"  - missed: `{k}` on `{c}`" for k, c in error.missed]
    else:
        lines.append("No deviations from the gold labels.")
    if result.uncovered:
        lines += ["", "## Missing eval cases", ""]
        lines += [f"- `{kind}` lacks a positive or a negative case" for kind in result.uncovered]
    return "\n".join(lines) + "\n"


def write_results(
    result: EvalResult, findings: dict[str, list[Finding]], out_dir: Path = DEFAULT_RESULTS_DIR
) -> Path:
    """Write the report (committed) and the raw findings (local only, see .gitignore)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = result.label or f"{result.mode}_{result.catalog_version}"
    report = out_dir / f"{stem}.md"
    report.write_text(render_report(result), encoding="utf-8")
    # Metrics as data, committed: the comparison report is built from these files.
    summary = result.model_dump(mode="json") | {"passed": result.passed}
    (out_dir / f"{stem}.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    dump = {
        case_id: [finding.model_dump(mode="json") for finding in found]
        for case_id, found in sorted(findings.items())
    }
    (out_dir / f"{stem}_findings.json").write_text(
        json.dumps(dump, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    return report
