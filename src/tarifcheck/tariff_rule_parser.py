"""Parse one line of the catalogue column "Regeln bezogen auf die Tarifmechanik".

Pure functions, no I/O. The parser classifies and structures a line; it does not
decide what a rule means. Lines that match no pattern are kept as ``RuleKind.OTHER``,
and target lists it cannot read unambiguously are flagged ``needs_interpretation``
(docs/open_questions.md, A-03).
"""

import html
import re

from tarifcheck.catalog import Age, Limit, Ref, RefKind, Rule, RuleKind, RuleSource

_POSITION = r"[A-Z]{2}\.\d{2}\.\d{4}"
_CHAPTER = r"[A-Z]{1,2}(?:\.\d{2})?"
_SERVICE_GROUP = r"LG-\d+"
_OPERATOR = r"<=|>=|<|>|=|≤|≥"
_OPERATORS = {"≤": "<=", "≥": ">="}

_SCOPE_RE = re.compile(
    rf"^Für alle Tarifpositionen (?:des \(Unter-\) Kapitels (?P<chapter>{_CHAPTER})"
    rf"|der Leistungsgruppe (?P<group>{_SERVICE_GROUP})) gilt: (?P<body>.+)$"
)
_TARGET_PREFIXES = (
    ("Nicht kumulierbar mit ", RuleKind.NOT_CUMULABLE),
    ("Nur kumulierbar mit ", RuleKind.ONLY_CUMULABLE),
    ("Kumulierbar mit ", RuleKind.CUMULABLE),
    ("Zuschlag zu ", RuleKind.SUPPLEMENT_TO),
)
_LEAD_TARGETS = (
    (RefKind.POSITION, re.compile(rf"({_POSITION})(?=\s|$)")),
    (RefKind.SERVICE_GROUP, re.compile(rf"({_SERVICE_GROUP})(?=\s|$)")),
    (RefKind.CHAPTER, re.compile(rf"({_CHAPTER})(?=\s|$)")),
)
# "LG-054 Positionen, kumulierbar mit ... aus den Kapiteln [CA.15]"
_COMPOSITE_RE = re.compile(r",\s+(?:kumulierbar mit|die mit)\b")
_BRACKET_CHAPTER_RE = re.compile(rf"\[({_CHAPTER})\]")
_PAREN_POSITION_RE = re.compile(rf"\(({_POSITION})\)")

_SIDE_RE = re.compile(r"^Bei dieser Leistung muss die Seite angegeben werden\.?$")
_QUANTITY_RE = re.compile(
    rf"^(?P<op>{_OPERATOR})\s*(?P<value>\d+) (?P<counted>Mal|Sitzung)(?:en)? pro (?P<per>.+)$"
)
_AGE_RE = re.compile(
    rf"^(?P<op>{_OPERATOR})\s*(?P<value>\d+) (?P<unit>Jahr|Monat|Woche|Tag)(?:en|e|n)?"
    r"(?: \((?P<tolerance>[+-]\d+) Tage?\))?$"
)
_AGE_UNITS = {"Jahr": "years", "Monat": "months", "Woche": "weeks", "Tag": "days"}
_SEXES = {"weiblich": "female", "männlich": "male"}

# Quantity limits the demo applies (docs/tardoc-rule-model.md). Limits per time
# window or per other unit need case history or data the demo does not have.
_DEMO_LIMIT_UNITS = frozenset({"Sitzung", "Seite", "Hauptleistung"})


def split_scope(line: str) -> tuple[Ref | None, str]:
    """Split "Für alle Tarifpositionen des (Unter-) Kapitels X gilt: <rule>" into scope and rule.

    Returns ``(None, line)`` for a rule stated for the position itself.
    """
    match = _SCOPE_RE.match(line)
    if not match:
        return None, line
    if match["chapter"]:
        return Ref(kind=RefKind.CHAPTER, ref=match["chapter"]), match["body"]
    return Ref(kind=RefKind.SERVICE_GROUP, ref=match["group"]), match["body"]


def _parse_targets(text: str) -> tuple[tuple[Ref, ...], bool]:
    """Read what a cumulation rule points at. Returns (targets, needs_interpretation)."""
    for kind, pattern in _LEAD_TARGETS:
        match = pattern.match(text)
        if not match:
            continue
        lead = Ref(kind=kind, ref=match[1])
        rest = text[match.end() :]
        if kind is RefKind.POSITION or not _COMPOSITE_RE.search(rest):
            return (lead,), False  # the rest is the title of the target
        extra = [Ref(kind=RefKind.CHAPTER, ref=ref) for ref in _BRACKET_CHAPTER_RE.findall(rest)]
        extra += [Ref(kind=RefKind.POSITION, ref=ref) for ref in _PAREN_POSITION_RE.findall(rest)]
        return (lead, *extra), True
    return (), True


def parse_rule_line(raw: str, *, rule_id: str, position_code: str, source: RuleSource) -> Rule:
    """Turn one rule line of a position into a structured ``Rule``."""
    scope, body = split_scope(html.unescape(raw).strip())
    fields: dict[str, object] = {
        "id": rule_id,
        "raw": raw,
        "scope": scope or Ref(kind=RefKind.POSITION, ref=position_code),
        "source": source,
    }

    for prefix, kind in _TARGET_PREFIXES:
        if body.startswith(prefix):
            targets, unclear = _parse_targets(body[len(prefix) :])
            return Rule(
                kind=kind,
                targets=targets,
                needs_interpretation=unclear,
                in_demo=bool(targets),
                **fields,
            )

    if _SIDE_RE.match(body):
        return Rule(kind=RuleKind.SIDE_REQUIRED, in_demo=True, **fields)

    if body in _SEXES:
        return Rule(kind=RuleKind.SEX, sex=_SEXES[body], in_demo=True, **fields)

    if match := _QUANTITY_RE.match(body):
        limit = Limit(
            op=_OPERATORS.get(match["op"], match["op"]),
            value=int(match["value"]),
            counted=match["counted"],
            per=match["per"],
        )
        in_demo = limit.counted == "Mal" and limit.per in _DEMO_LIMIT_UNITS
        return Rule(kind=RuleKind.QUANTITY, limit=limit, in_demo=in_demo, **fields)

    if match := _AGE_RE.match(body):
        age = Age(
            op=_OPERATORS.get(match["op"], match["op"]),
            value=int(match["value"]),
            unit=_AGE_UNITS[match["unit"]],
            tolerance_days=int(match["tolerance"]) if match["tolerance"] else None,
        )
        return Rule(kind=RuleKind.AGE, age=age, in_demo=True, **fields)

    return Rule(kind=RuleKind.OTHER, in_demo=False, **fields)
