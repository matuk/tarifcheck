"""Documentation check: Claude reads the free text and reports MISSING, UNSUPPORTED, QUANTITY.

Claude never checks tariff rules (that is ``rules.py``). Its answer is a structured
output bound to a JSON schema (decision D-17), and nothing it says is trusted as is:
``apply_guardrails`` drops every reported finding whose code or quote does not hold.
"""

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from tarifcheck.cases import Case
from tarifcheck.catalog import Catalog
from tarifcheck.findings import Evidence, Finding, FindingType

ENV_MODEL = "TARIFCHECK_MODEL"
DEFAULT_MODEL = "claude-sonnet-5-5"
DEFAULT_PROMPTS_DIR = Path("prompts")
DEFAULT_PROMPT_VERSION = "v1"
PROMPT_NAME = "doc_check"
MAX_TOKENS = 16000
EFFORT = "medium"  # changed only together with an eval run on the dev split

# Reasons why a reported finding is dropped (docs/decisions.md, D-18 and D-19).
DROP_UNKNOWN_CODE = "code_not_in_catalogue"
DROP_ALREADY_BILLED = "missing_but_billed"
DROP_NOT_BILLED = "not_billed"
DROP_QUOTE_NOT_VERBATIM = "quote_not_verbatim"
DROP_NO_QUOTE = "quote_required"
DROP_QUANTITY = "quantity_not_different"
DROP_DUPLICATE = "duplicate"


class CheckerError(Exception):
    """The model gave no usable answer. The case counts as failed, never as clean."""


class ReportedFinding(BaseModel):
    """One finding as the model reports it. Part of the JSON schema sent to the API."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["MISSING", "UNSUPPORTED", "QUANTITY"]
    code: str
    evidence: Literal["quote", "not_documented"]
    quote: str | None
    documented_quantity: int | None


class Report(BaseModel):
    model_config = ConfigDict(extra="forbid")

    findings: list[ReportedFinding]


@dataclass(frozen=True)
class Prompt:
    version: str
    text: str


@dataclass(frozen=True)
class CheckResult:
    findings: list[Finding]
    drops: Counter[str] = field(default_factory=Counter)  # reason -> dropped findings
    usage: dict[str, int] = field(default_factory=dict)  # token counts of the request


def load_prompt(
    version: str = DEFAULT_PROMPT_VERSION, directory: Path = DEFAULT_PROMPTS_DIR
) -> Prompt:
    path = directory / f"{PROMPT_NAME}_{version}.md"
    if not path.is_file():
        raise FileNotFoundError(f"No prompt {path}")
    return Prompt(version=version, text=path.read_text(encoding="utf-8").strip())


def catalog_block(catalog: Catalog) -> str:
    """One line per position: code, type, title (decision D-20). Stable, so it caches."""
    lines = [f"{p.code}\t{p.type}\t{p.title}" for p in catalog.positions]
    header = f"TARDOC {catalog.meta.technical_version}: code<TAB>type<TAB>title"
    return "\n".join(["<catalogue>", header, *lines, "</catalogue>"])


def case_message(case: Case, catalog: Catalog) -> str:
    """The documentation and the billed lines. Patient data is not sent (decision D-20)."""
    lines = []
    for item in case.services:
        title = (
            catalog.get(item.code).title if catalog.has_code(item.code) else "(not in catalogue)"
        )
        side = item.side.value if item.side else "-"
        lines.append(f"{item.code}\t{item.quantity}\t{side}\t{title}")
    return "\n".join(
        [
            "<documentation>",
            case.documentation,
            "</documentation>",
            "<billed_services>",
            "code<TAB>quantity<TAB>side<TAB>title",
            *lines,
            "</billed_services>",
        ]
    )


def build_request(case: Case, catalog: Catalog, prompt: Prompt, model: str) -> dict[str, Any]:
    """Arguments of ``client.messages.parse``. The catalogue comes first and is cached,
    so a change of the instructions does not invalidate it."""
    return {
        "model": model,
        "max_tokens": MAX_TOKENS,
        "system": [
            {
                "type": "text",
                "text": catalog_block(catalog),
                "cache_control": {"type": "ephemeral"},
            },
            {"type": "text", "text": prompt.text},
        ],
        "messages": [{"role": "user", "content": case_message(case, catalog)}],
        "output_config": {"effort": EFFORT},
        "output_format": Report,
    }


def _squash(text: str) -> str:
    return " ".join(text.split())


def _drop_reason(reported: ReportedFinding, case: Case, catalog: Catalog, billed: dict[str, int]):
    if not catalog.has_code(reported.code):
        return DROP_UNKNOWN_CODE
    if reported.type == "MISSING" and reported.code in billed:
        return DROP_ALREADY_BILLED
    if reported.type != "MISSING" and reported.code not in billed:
        return DROP_NOT_BILLED
    if reported.evidence == "quote":
        quote = _squash(reported.quote or "")
        if not quote or quote not in _squash(case.documentation):
            return DROP_QUOTE_NOT_VERBATIM
    elif reported.type != "UNSUPPORTED":
        return DROP_NO_QUOTE
    if reported.type == "QUANTITY" and (
        reported.documented_quantity is None
        or reported.documented_quantity < 0
        or reported.documented_quantity == billed[reported.code]
    ):
        return DROP_QUANTITY
    return None


def _message(reported: ReportedFinding, title: str, billed: int | None) -> str:
    position = f"{reported.code} «{title}»"
    if reported.type == "MISSING":
        return f"{position} ist dokumentiert, aber nicht erfasst."
    if reported.type == "QUANTITY":
        return (
            f"{position}: Menge {billed} erfasst, laut Dokumentation "
            f"{reported.documented_quantity}."
        )
    if reported.evidence == "quote":
        return f"{position} ist erfasst, die Dokumentation spricht dagegen."
    return f"{position} ist erfasst, aber nicht dokumentiert."


def apply_guardrails(
    report: Report, case: Case, catalog: Catalog, *, prompt_version: str, model: str
) -> tuple[list[Finding], Counter[str]]:
    """Keep only findings whose code and evidence hold; count the rest by reason."""
    billed: dict[str, int] = {}
    for item in case.services:
        billed[item.code] = billed.get(item.code, 0) + item.quantity

    findings: list[Finding] = []
    drops: Counter[str] = Counter()
    seen: set[tuple[str, str]] = set()
    for reported in report.findings:
        reason = _drop_reason(reported, case, catalog, billed)
        if reason is None and (reported.type, reported.code) in seen:
            reason = DROP_DUPLICATE
        if reason:
            drops[reason] += 1
            continue
        seen.add((reported.type, reported.code))
        with_quote = reported.evidence == "quote"
        is_quantity = reported.type == "QUANTITY"
        findings.append(
            Finding(
                case_id=case.id,
                type=FindingType(reported.type),
                code=reported.code,
                evidence=Evidence(reported.evidence),
                quote=_squash(reported.quote or "") if with_quote else None,
                billed_quantity=billed.get(reported.code),
                documented_quantity=reported.documented_quantity if is_quantity else None,
                prompt_version=prompt_version,
                model=model,
                message=_message(
                    reported, catalog.get(reported.code).title, billed.get(reported.code)
                ),
                catalog_version=catalog.meta.technical_version,
            )
        )
    return findings, drops


def _usage(response: Any) -> dict[str, int]:
    usage = getattr(response, "usage", None)
    names = (
        "input_tokens",
        "cache_creation_input_tokens",
        "cache_read_input_tokens",
        "output_tokens",
    )
    return {name: getattr(usage, name, None) or 0 for name in names}


def check_case_with_claude(
    case: Case, catalog: Catalog, *, client: Any, prompt: Prompt, model: str = DEFAULT_MODEL
) -> CheckResult:
    """One request per case. ``client`` is an ``anthropic.Anthropic`` (or a fake in tests)."""
    response = client.messages.parse(**build_request(case, catalog, prompt, model))
    # Check why the model stopped before reading the content.
    if response.stop_reason in ("refusal", "max_tokens"):
        raise CheckerError(f"{case.id}: no answer (stop_reason {response.stop_reason})")
    report = response.parsed_output
    if report is None:
        raise CheckerError(f"{case.id}: the answer holds no structured output")
    findings, drops = apply_guardrails(
        report, case, catalog, prompt_version=prompt.version, model=response.model
    )
    return CheckResult(findings=findings, drops=drops, usage=_usage(response))
