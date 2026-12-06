"""Deterministic rule check of the services recorded for one case. No LLM involved.

Every rule applied here has a source: a row of the catalogue column "Regeln bezogen
auf die Tarifmechanik", a general interpretation (GI) of the catalogue, or Annex B.
The semantics are described in docs/tardoc-rule-model.md, the assumptions A-xx in
docs/open_questions.md. Each assumption is a field of ``RuleSettings`` and is named
on every finding that depends on it.

One case is one session (decision D-12), so "pro Sitzung" means "in this case".
"""

import html
import operator
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict

from tarifcheck.cases import DAYS_PER_MONTH, MONTHS_PER_YEAR, Case, ServiceItem
from tarifcheck.catalog import (
    Catalog,
    FlatRateCatalog,
    Position,
    Ref,
    RefKind,
    Rule,
    RuleKind,
)
from tarifcheck.findings import Finding, FindingType

# Sources that are not a catalogue row.
GI_SERVICE_TYPES = "GI-06"
GI_APPLICATION = "GI-15"
GI_HIERARCHY = "GI-16"
GI_SIDE = "GI-17"
ANNEX_B_FLAT_RATE = "Anhang B (Anwendungsmodalitäten), Ziff. 6.1 Abs. 1"

# Rules of the engine that have no catalogue row of their own.
RULE_UNKNOWN_CODE = "tarifcheck/unknown_code"
RULE_FLAT_RATE_MIX = "tarifcheck/flat_rate_mix"
RULE_SIDE_IN_TITLE = "tarifcheck/side_in_title"
RULE_PARENT_COLUMN = "tarifcheck/parent_column"

TYPE_SUPPLEMENT = "Z"
TYPE_REFERENCE = "R"
TYPE_PERCENTAGE = "B"  # percentage supplements are out of scope for the demo

PER_SESSION = "Sitzung"
PER_SIDE = "Seite"
PER_MAIN_SERVICE = "Hauptleistung"
SIDE_IN_TITLE = "pro Seite"  # wording of GI-17

_OPERATORS: dict[str, Callable[[int, int], bool]] = {
    "<=": operator.le,
    "<": operator.lt,
    ">=": operator.ge,
    ">": operator.gt,
    "=": operator.eq,
}
_AGE_UNIT_DAYS = {
    "years": MONTHS_PER_YEAR * DAYS_PER_MONTH,
    "months": DAYS_PER_MONTH,
    "weeks": 7,
    "days": 1,
}
_SEX_LABELS = {"female": "weiblich", "male": "männlich"}
_PERMISSIONS = (RuleKind.CUMULABLE, RuleKind.ONLY_CUMULABLE)


class RuleSettings(BaseModel):
    """The documented assumptions, switchable until a medical coder confirms them."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    # A-01: "Nur kumulierbar mit" is an exhaustive list.
    only_cumulable_is_exhaustive: bool = True
    # A-01: a reference service with its own "Kumulierbar mit" list needs one of them.
    reference_needs_listed_service: bool = True
    # A-02: a prohibition and a permission on the same GI-16 level: the prohibition wins.
    prohibition_wins_tie: bool = True
    # A-03: a rule line that names several targets is applied to their union.
    apply_composite_targets: bool = True
    # A-04: the column "Parent" counts as main service next to the "Zuschlag zu" rules.
    parent_column_counts: bool = True


DEFAULT_SETTINGS = RuleSettings()


@dataclass(frozen=True)
class _Session:
    """The recorded services of a case, resolved against the catalogue."""

    case: Case
    catalog: Catalog
    flat_rates: FlatRateCatalog | None
    settings: RuleSettings

    @property
    def quantities(self) -> Counter[str]:
        totals: Counter[str] = Counter()
        for item in self.case.services:
            totals[item.code] += item.quantity
        return totals

    @property
    def positions(self) -> list[Position]:
        """Recorded TARDOC positions, in the order of first recording."""
        codes = dict.fromkeys(item.code for item in self.case.services)
        return [position for code in codes if (position := self.catalog.get(code))]

    @property
    def codes(self) -> frozenset[str]:
        return frozenset(position.code for position in self.positions)

    def items(self, code: str) -> list[ServiceItem]:
        return [item for item in self.case.services if item.code == code]

    def rules(self, position: Position, *kinds: RuleKind) -> list[Rule]:
        """The rules of a position that the demo applies."""
        if position.type == TYPE_PERCENTAGE:
            return []
        return [
            rule
            for rule in position.rules
            if rule.kind in kinds
            and rule.in_demo
            and (self.settings.apply_composite_targets or not rule.needs_interpretation)
        ]

    def main_services(self, position: Position) -> frozenset[str]:
        if self.settings.parent_column_counts:
            return self.catalog.main_services(position)
        rules = self.rules(position, RuleKind.SUPPLEMENT_TO)
        return frozenset().union(*(self.catalog.target_codes(rule) for rule in rules))

    def finding(
        self,
        kind: FindingType,
        code: str,
        message: str,
        *,
        rule: Rule | None = None,
        rule_id: str | None = None,
        sources: Iterable[str] = (),
        related: Iterable[str] = (),
        assumptions: Iterable[str] = (),
    ) -> Finding:
        row = (_row(rule),) if rule else ()
        return Finding(
            case_id=self.case.id,
            type=kind,
            code=code,
            related_codes=tuple(sorted(related)),
            rule_id=rule.id if rule else rule_id,
            rule_text=rule.raw if rule else None,
            sources=(*row, *sources),
            assumptions=tuple(sorted(set(assumptions))),
            message=message,
            catalog_version=self.catalog.meta.technical_version,
        )


def _row(rule: Rule) -> str:
    source = rule.source
    return f"{source.sheet}, «{source.column}», {source.code}, Zeile {source.line}"


def _composite(rules: Iterable[Rule]) -> tuple[str, ...]:
    return ("A-03",) if any(rule.needs_interpretation for rule in rules) else ()


def _listing(codes: Iterable[str]) -> str:
    return ", ".join(sorted(codes))


# --- codes and tariffs ----------------------------------------------------------------


def _unknown_codes(session: _Session) -> Iterator[Finding]:
    version = session.catalog.meta.technical_version
    for code in dict.fromkeys(item.code for item in session.case.services):
        if session.catalog.has_code(code):
            continue
        if session.flat_rates is not None and session.flat_rates.has_code(code):
            continue
        yield session.finding(
            FindingType.UNKNOWN_CODE,
            code,
            f"Der Code {code} ist im TARDOC-Katalog {version} nicht enthalten.",
            rule_id=RULE_UNKNOWN_CODE,
            sources=(f"Katalog TARDOC {version}, Blatt Tarifpositionen",),
        )


def _flat_rate_mix(session: _Session) -> Iterator[Finding]:
    """Annex B 6.1: a flat rate excludes single services within the same treatment."""
    if session.flat_rates is None or not session.codes:
        return
    recorded = dict.fromkeys(item.code for item in session.case.services)
    for code in recorded:
        if session.flat_rates.has_code(code):
            yield session.finding(
                FindingType.FLAT_RATE_MIX,
                code,
                f"Die Pauschale {code} ist zusammen mit TARDOC-Einzelleistungen erfasst "
                f"({_listing(session.codes)}). Innerhalb einer ambulanten Behandlung ist die "
                "Kombination ausgeschlossen.",
                rule_id=RULE_FLAT_RATE_MIX,
                sources=(ANNEX_B_FLAT_RATE,),
                related=session.codes,
            )


# --- quantities and side --------------------------------------------------------------


def _quantity(session: _Session, position: Position) -> Iterator[Finding]:
    code = position.code
    total = session.quantities[code]
    for rule in session.rules(position, RuleKind.QUANTITY):
        limit = rule.limit
        allowed = _OPERATORS[limit.op]
        text = f"{limit.op} {limit.value} Mal pro {limit.per}"
        if limit.per == PER_SESSION and not allowed(total, limit.value):
            yield session.finding(
                FindingType.QUANTITY_SESSION,
                code,
                f"{code} ist {total}-mal erfasst, erlaubt ist {text}.",
                rule=rule,
                sources=(GI_APPLICATION,),
            )
        elif limit.per == PER_SIDE:
            per_side = Counter()
            for item in session.items(code):
                if item.side is not None:  # a missing side is its own finding
                    per_side[item.side] += item.quantity
            over = {side: n for side, n in per_side.items() if not allowed(n, limit.value)}
            if over:
                sides = ", ".join(
                    f"Seite {side.value}: {n}-mal" for side, n in sorted(over.items())
                )
                yield session.finding(
                    FindingType.QUANTITY_SIDE,
                    code,
                    f"{code} ist zu oft erfasst ({sides}), erlaubt ist {text}.",
                    rule=rule,
                    sources=(GI_SIDE,),
                )
        elif limit.per == PER_MAIN_SERVICE and position.type == TYPE_SUPPLEMENT:
            mains = session.main_services(position) & session.codes
            main_quantity = sum(session.quantities[main] for main in mains)
            # Without a main service the supplement gets SUPPLEMENT_WITHOUT_MAIN instead.
            if mains and not allowed(total, limit.value * main_quantity):
                yield session.finding(
                    FindingType.QUANTITY_MAIN_SERVICE,
                    code,
                    f"{code} ist {total}-mal erfasst bei {main_quantity} Hauptleistung(en) "
                    f"({_listing(mains)}), erlaubt ist {text}.",
                    rule=rule,
                    related=mains,
                )
        # "pro Hauptleistung" on a reference service: no main service is stated (A-06).


def _side(session: _Session, position: Position) -> Iterator[Finding]:
    if all(item.side is not None for item in session.items(position.code)):
        return
    rules = session.rules(position, RuleKind.SIDE_REQUIRED)
    if rules:
        yield session.finding(
            FindingType.SIDE_MISSING,
            position.code,
            f"Bei {position.code} muss die Seite angegeben werden, sie fehlt.",
            rule=rules[0],
            sources=(GI_SIDE,),
        )
    elif SIDE_IN_TITLE in position.title and position.type != TYPE_PERCENTAGE:
        yield session.finding(
            FindingType.SIDE_MISSING,
            position.code,
            f"{position.code} gilt «{SIDE_IN_TITLE}», die Seitenangabe fehlt.",
            rule_id=RULE_SIDE_IN_TITLE,
            sources=(GI_SIDE, f"Bezeichnung der Position {position.code}"),
        )


# --- supplements and reference services -----------------------------------------------


def _supplement(session: _Session, position: Position) -> Iterator[Finding]:
    if position.type != TYPE_SUPPLEMENT:
        return
    mains = session.main_services(position)
    if not mains or mains & session.codes:
        return
    rules = session.rules(position, RuleKind.SUPPLEMENT_TO)
    yield session.finding(
        FindingType.SUPPLEMENT_WITHOUT_MAIN,
        position.code,
        f"Der Zuschlag {position.code} ist ohne Hauptleistung erfasst "
        f"(verlangt: {_listing(mains)}).",
        rule=rules[0] if rules else None,
        rule_id=RULE_PARENT_COLUMN,
        sources=(GI_SERVICE_TYPES,),
    )


def _reference(session: _Session, position: Position) -> Iterator[Finding]:
    """A-01: a reference service that lists its services needs one of them."""
    if position.type != TYPE_REFERENCE or not session.settings.reference_needs_listed_service:
        return
    permissions = session.rules(position, *_PERMISSIONS)
    own = [
        rule
        for rule in permissions
        if rule.kind is RuleKind.CUMULABLE and rule.scope.kind is RefKind.POSITION
    ]
    if not own:
        return
    listed = frozenset().union(*(session.catalog.target_codes(rule) for rule in permissions))
    if listed & (session.codes - {position.code}):
        return
    yield session.finding(
        FindingType.REFERENCE_MISSING,
        position.code,
        f"Die Referenzleistung {position.code} ist ohne eine der Leistungen erfasst, "
        "mit denen sie laut Katalog kumulierbar ist.",
        rule=own[0],
        sources=(GI_SERVICE_TYPES,),
        assumptions=("A-01", *_composite(own)),
    )


# --- cumulation -----------------------------------------------------------------------


def _level(scope: Ref) -> tuple[int, int]:
    """Rank of a rule by GI-16: chapter, subchapter, then position and service group."""
    if scope.kind is RefKind.CHAPTER:
        return (0, len(scope.ref))
    return (1, 0)


def _only_cumulable(session: _Session, position: Position) -> Iterator[Finding]:
    """A-01: "Nur kumulierbar mit" is exhaustive."""
    only = session.rules(position, RuleKind.ONLY_CUMULABLE)
    if not only or not session.settings.only_cumulable_is_exhaustive:
        return
    catalog = session.catalog
    permissions = session.rules(position, *_PERMISSIONS)
    allowed = set().union(*(catalog.target_codes(rule) for rule in permissions))
    allowed |= session.main_services(position) | catalog.supplements(position.code)
    # GI-15: the cumulation rules of a main service also hold for its supplements.
    allowed |= set().union(*(catalog.supplements(code) for code in allowed))
    others = session.codes - allowed - {position.code}
    if others:
        yield session.finding(
            FindingType.ONLY_CUMULABLE,
            position.code,
            f"{position.code} ist nur mit bestimmten Leistungen kumulierbar, "
            f"nicht mit {_listing(others)}.",
            rule=only[0],
            sources=(GI_APPLICATION,),
            related=others,
            assumptions=("A-01", *_composite(permissions)),
        )


@dataclass(frozen=True)
class _Exclusion:
    code: str
    other: str
    rule: Rule
    tie: bool  # a permission on the same GI-16 level exists (A-02)


def _exclusions(session: _Session, position: Position) -> Iterator[_Exclusion]:
    """Recorded codes that ``position`` must not be combined with, after GI-16."""
    catalog = session.catalog
    permissions = session.rules(position, *_PERMISSIONS)
    prohibitions = session.rules(position, RuleKind.NOT_CUMULABLE)
    for other in sorted(session.codes - {position.code}):
        against = [rule for rule in prohibitions if other in catalog.target_codes(rule)]
        if not against:
            continue
        strongest = max(against, key=lambda rule: _level(rule.scope))
        level = _level(strongest.scope)
        permitted = [
            _level(rule.scope) for rule in permissions if other in catalog.target_codes(rule)
        ]
        best_permission = max(permitted, default=None)
        if best_permission is not None and best_permission > level:
            continue  # GI-16: the rule of the lowest level concerned applies
        tie = best_permission == level
        if tie and not session.settings.prohibition_wins_tie:
            continue
        yield _Exclusion(position.code, other, strongest, tie)


def _not_cumulable(session: _Session) -> Iterator[Finding]:
    """One finding per pair, on the alphabetically first code if both exclude each other."""
    by_pair: dict[frozenset[str], list[_Exclusion]] = {}
    for position in session.positions:
        for exclusion in _exclusions(session, position):
            by_pair.setdefault(frozenset({exclusion.code, exclusion.other}), []).append(exclusion)

    by_code: dict[str, list[tuple[_Exclusion, bool]]] = {}
    for directions in by_pair.values():
        reported = min(directions, key=lambda exclusion: exclusion.code)
        assumed = all(exclusion.tie for exclusion in directions)
        by_code.setdefault(reported.code, []).append((reported, assumed))

    for code, exclusions in by_code.items():
        first = exclusions[0][0]
        others = [exclusion.other for exclusion, _ in exclusions]
        supplements = session.catalog.supplements(code) & session.codes
        inherited = (
            f" Das gilt auch für die erfassten Zuschläge {_listing(supplements)}."
            if supplements
            else ""
        )
        yield session.finding(
            FindingType.NOT_CUMULABLE,
            code,
            f"{code} ist in derselben Sitzung nicht kumulierbar mit {_listing(others)}.{inherited}",
            rule=first.rule,
            sources=(GI_APPLICATION, GI_HIERARCHY),
            related=others,
            assumptions=("A-02",) if any(assumed for _, assumed in exclusions) else (),
        )


# --- patient --------------------------------------------------------------------------


def _patient(session: _Session, position: Position) -> Iterator[Finding]:
    patient = session.case.patient
    code = position.code
    for rule in session.rules(position, RuleKind.SEX):
        if rule.sex != patient.sex:
            yield session.finding(
                FindingType.SEX,
                code,
                f"{code} ist nur für das Geschlecht «{_SEX_LABELS[rule.sex]}» vorgesehen.",
                rule=rule,
            )
            break
    for rule in session.rules(position, RuleKind.AGE):
        age = rule.age
        threshold = age.value * _AGE_UNIT_DAYS[age.unit] + (age.tolerance_days or 0)
        if not _OPERATORS[age.op](patient.age.in_days, threshold):
            years, months, days = patient.age.years, patient.age.months, patient.age.days
            yield session.finding(
                FindingType.AGE,
                code,
                f"{code} verlangt das Alter «{html.unescape(rule.raw)}», erfasst sind "
                f"{years} Jahre, {months} Monate, {days} Tage.",
                rule=rule,
                assumptions=("A-07",),
            )
            break


# --- entry point ----------------------------------------------------------------------


def check_case(
    case: Case,
    catalog: Catalog,
    flat_rates: FlatRateCatalog | None = None,
    settings: RuleSettings = DEFAULT_SETTINGS,
) -> list[Finding]:
    """All rule findings of a case, at most one per finding type and code, sorted."""
    session = _Session(case, catalog, flat_rates, settings)
    found = [*_unknown_codes(session), *_flat_rate_mix(session), *_not_cumulable(session)]
    for position in session.positions:
        for check in (_quantity, _side, _supplement, _reference, _only_cumulable, _patient):
            found.extend(check(session, position))
    unique: dict[tuple[str, str], Finding] = {}
    for finding in found:
        unique.setdefault(finding.key, finding)
    return sorted(unique.values(), key=lambda finding: (finding.code, finding.type.value))
