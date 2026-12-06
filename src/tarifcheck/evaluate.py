"""Compare findings with the gold labels: precision and recall per finding type.

Findings are matched on (case, type, code). ``evals/gold.json`` is written by a human
and never changed by this code.
"""

import json
from collections import Counter
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from tarifcheck.cases import Case
from tarifcheck.findings import Finding, FindingType

DEFAULT_GOLD_PATH = Path("evals/gold.json")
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

    @property
    def passed(self) -> bool:
        """Target for the rule check: precision and recall 1.0, every type covered."""
        return not self.errors and not self.uncovered and self.total.true_positives > 0


def load_gold(path: Path = DEFAULT_GOLD_PATH) -> Gold:
    if not path.is_file():
        raise GoldError(f"No gold labels at {path}. They are written by a human.")
    return Gold.model_validate_json(path.read_text(encoding="utf-8"))


def evaluate(
    cases: list[Case],
    gold: Gold,
    findings: dict[str, list[Finding]],
    *,
    mode: str,
    types: tuple[FindingType, ...],
    catalog_version: str,
    gold_path: Path = DEFAULT_GOLD_PATH,
) -> EvalResult:
    """Score the findings of ``types`` for every case; each case needs a gold entry."""
    if gold.catalog_version != catalog_version:
        raise GoldError(
            f"The gold labels are for catalogue {gold.catalog_version}, "
            f"the findings for {catalog_version}."
        )
    known = {case.id for case in cases}
    unlabelled = sorted(known - set(gold.cases))
    orphaned = sorted(set(gold.cases) - known)
    if unlabelled or orphaned:
        raise GoldError(
            f"Cases without gold labels: {unlabelled or 'none'}. "
            f"Gold labels without a case: {orphaned or 'none'}."
        )

    in_scope = {kind.value for kind in types}
    by_type = {kind.value: TypeMetrics() for kind in types}
    errors: list[CaseError] = []
    assumptions: Counter[str] = Counter()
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
        expected_types = {kind for kind, _ in expected}
        for kind in expected_types:
            by_type[kind].positive_cases += 1
        for kind in (set(case.rule_types) & in_scope) - expected_types:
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
        positive_cases=sum(1 for case in cases if gold.cases[case.id]),
        negative_cases=sum(1 for case in cases if not gold.cases[case.id]),
    )
    return EvalResult(
        mode=mode,
        catalog_version=catalog_version,
        gold_path=str(gold_path),
        cases=len(cases),
        by_type=by_type,
        total=total,
        errors=errors,
        findings_by_assumption=dict(sorted(assumptions.items())),
        uncovered=[k for k, m in by_type.items() if not (m.positive_cases and m.negative_cases)],
    )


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
        "(target: precision and recall 1.0, a positive and a negative case per finding type)",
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
    lines += ["", "## Findings that depend on an assumption", ""]
    if result.findings_by_assumption:
        lines += ["| Assumption (docs/open_questions.md) | Findings |", "| --- | --- |"]
        lines += [f"| {name} | {count} |" for name, count in result.findings_by_assumption.items()]
    else:
        lines.append("None.")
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
    stem = f"{result.mode}_{result.catalog_version}"
    report = out_dir / f"{stem}.md"
    report.write_text(render_report(result), encoding="utf-8")
    dump = {
        case_id: [finding.model_dump(mode="json") for finding in found]
        for case_id, found in sorted(findings.items())
    }
    (out_dir / f"{stem}_findings.json").write_text(
        json.dumps(dump, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    return report
