"""Keyword baseline for the documentation check: no language model, no understanding.

It looks for the words of the catalogue titles in the documentation. It knows nothing
about negation, paraphrase or typing errors; the eval report shows what Claude adds
beyond that. Its findings pass the same guardrails as Claude's (``apply_guardrails``).
No tariff code appears in the logic: keywords and minute units come from the titles.
"""

import re

from tarifcheck.cases import Case
from tarifcheck.catalog import Catalog, Position
from tarifcheck.claude_checker import CheckResult, Report, ReportedFinding, apply_guardrails

BASELINE_NAME = "keyword-baseline"
BASELINE_VERSION = "v1"  # changed like a prompt: only with an eval run on the dev split

MIN_KEYWORD_LENGTH = 2  # abbreviations such as EKG, MR and CT carry the meaning of a title
# Words of the tariff wording that say nothing about the service.
_STOP_WORD_TEXT = """
erste erster erstes jede jeder jedes weitere weiterer weiteres inkl exkl oder und durch nach
beim einer eines einem einen eine ohne sowie über unter mehr seite sitzung zuschlag position
positionen leistung leistungen untersuchung aufnahme ärztliche ärztlicher ärztlichen
nichtärztliche bezw usw mind ab am an auf aus bei bis das dem den der des die für im in ist
je mit pro um von vor zu zum zur min cm mm bzw
"""
STOP_WORDS = frozenset(_STOP_WORD_TEXT.split())
_WORD_RE = re.compile(r"[a-zäöüéèàç]+")
_PER_MINUTE_RE = re.compile(r"(?:pro|jede weitere) 1 Min\.")
_FIRST_MINUTES_RE = re.compile(r"erste (\d+) Min\.")
_MINUTES_RE = re.compile(r"(\d+)\s*Min(?:uten|\.)?")
_SENTENCE_RE = re.compile(r"[^.!?]+[.!?]?")


def keywords(title: str) -> tuple[str, ...]:
    """The significant words of a catalogue title, lower-cased, in order, without repeats."""
    words = _WORD_RE.findall(title.lower())
    kept = [w for w in words if len(w) >= MIN_KEYWORD_LENGTH and w not in STOP_WORDS]
    return tuple(dict.fromkeys(kept))


_KEYWORDS: dict[str, dict[str, tuple[str, ...]]] = {}  # per catalogue version


def _catalog_keywords(catalog: Catalog) -> dict[str, tuple[str, ...]]:
    version = catalog.meta.technical_version
    if version not in _KEYWORDS:
        _KEYWORDS[version] = {p.code: keywords(p.title) for p in catalog.positions}
    return _KEYWORDS[version]


def _find(keyword: str, text: str) -> str | None:
    """The word of ``text`` that starts with the keyword, as written there."""
    match = re.search(rf"\b{re.escape(keyword)}\w*", text, flags=re.IGNORECASE)
    return match.group(0) if match else None


def _first_minutes(position: Position, catalog: Catalog) -> int:
    """Minutes covered by the main service of a "jede weitere 1 Min." supplement."""
    for parent in catalog.main_services(position):
        if catalog.has_code(parent) and (m := _FIRST_MINUTES_RE.search(catalog.get(parent).title)):
            return int(m[1])
    return 0


def _documented_minutes(position: Position, words: tuple[str, ...], case: Case):
    """A number of minutes in a sentence that names the position. Returns (minutes, quote)."""
    for sentence in _SENTENCE_RE.findall(case.documentation):
        if any(_find(word, sentence) for word in words) and (m := _MINUTES_RE.search(sentence)):
            return int(m[1]), m.group(0)
    return None


def baseline_report(case: Case, catalog: Catalog) -> Report:
    by_code = _catalog_keywords(catalog)
    billed = {item.code for item in case.services}
    findings: list[ReportedFinding] = []

    for position in catalog.positions:
        words = by_code[position.code]
        if position.code in billed or position.type != "H" or not words:
            continue
        found = [_find(word, case.documentation) for word in words]
        if all(found):
            findings.append(
                ReportedFinding(
                    type="MISSING",
                    code=position.code,
                    evidence="quote",
                    quote=found[0],
                    documented_quantity=None,
                )
            )

    for code in sorted(billed):
        if not catalog.has_code(code) or not by_code[code]:
            continue
        position, words = catalog.get(code), by_code[code]
        if not any(_find(word, case.documentation) for word in words):
            findings.append(
                ReportedFinding(
                    type="UNSUPPORTED",
                    code=code,
                    evidence="not_documented",
                    quote=None,
                    documented_quantity=None,
                )
            )
        elif _PER_MINUTE_RE.search(position.title) and (
            documented := _documented_minutes(position, words, case)
        ):
            minutes, quote = documented
            findings.append(
                ReportedFinding(
                    type="QUANTITY",
                    code=code,
                    evidence="quote",
                    quote=quote,
                    documented_quantity=minutes - _first_minutes(position, catalog),
                )
            )
    return Report(findings=findings)


def check_case_with_baseline(case: Case, catalog: Catalog) -> CheckResult:
    findings, drops = apply_guardrails(
        baseline_report(case, catalog),
        case,
        catalog,
        prompt_version=f"baseline_{BASELINE_VERSION}",
        model=BASELINE_NAME,
    )
    return CheckResult(findings=findings, drops=drops)
