"""Data model of the imported, versioned TARDOC catalogue.

The catalogue JSON is written by ``tarifcheck.tariff_import`` and read by everything
else through ``load_catalog``. Each position lists every rule that applies to it,
including rules that the source file states for a whole chapter or service group.
Rule targets stay references (position, chapter or service group) and are expanded
to position codes with ``Catalog.target_codes``.
"""

from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, PrivateAttr

CATALOG_FILENAME = "catalog.json"
FLAT_RATES_FILENAME = "flat_rates.json"
DEFAULT_DATA_DIR = Path("data/tariff")

Operator = Literal["<=", "<", ">=", ">", "="]


class RefKind(StrEnum):
    POSITION = "position"
    CHAPTER = "chapter"
    SERVICE_GROUP = "service_group"


class RuleKind(StrEnum):
    NOT_CUMULABLE = "not_cumulable"  # "Nicht kumulierbar mit"
    CUMULABLE = "cumulable"  # "Kumulierbar mit" (see assumption A-01)
    ONLY_CUMULABLE = "only_cumulable"  # "Nur kumulierbar mit"
    SUPPLEMENT_TO = "supplement_to"  # "Zuschlag zu"
    SIDE_REQUIRED = "side_required"  # "Bei dieser Leistung muss die Seite angegeben werden"
    QUANTITY = "quantity"  # "<= 1 Mal pro Sitzung"
    SEX = "sex"  # "weiblich"
    AGE = "age"  # "<= 16 Jahre (+30 Tage)"
    OTHER = "other"  # kept verbatim, never applied


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Ref(_Model):
    """Reference to a position, a chapter or a service group (Leistungsgruppe)."""

    kind: RefKind
    ref: str


class Limit(_Model):
    """Quantity limit, e.g. "<= 15 Mal pro Sitzung" or "<= 4 Sitzungen pro 360 Tage"."""

    op: Operator
    value: int
    counted: str  # what is counted, as printed: "Mal" or "Sitzung"
    per: str  # the unit as printed: "Sitzung", "Seite", "90 Tage", ...


class Age(_Model):
    op: Operator
    value: int
    unit: Literal["years", "months", "weeks", "days"]
    tolerance_days: int | None = None  # signed, e.g. +30 or -30


class RuleSource(_Model):
    """Where a rule is printed in the source file."""

    sheet: str
    column: str
    code: str
    line: int  # 1-based line within the cell


class Rule(_Model):
    id: str
    kind: RuleKind
    raw: str  # the line as printed in the catalogue
    in_demo: bool  # rule type is in scope per docs/tardoc-rule-model.md
    scope: Ref  # position itself, or the chapter / service group the rule is stated for
    targets: tuple[Ref, ...] = ()
    limit: Limit | None = None
    age: Age | None = None
    sex: Literal["female", "male"] | None = None
    needs_interpretation: bool = False  # see docs/open_questions.md (A-03)
    source: RuleSource


class Position(_Model):
    code: str
    title: str
    interpretation: str | None = None
    type: str  # H main service, Z supplement, R changeover time, B percentage supplement
    chapter: str
    parents: tuple[str, ...] = ()
    al: float | None = None  # normalised taxpoints, medical service
    ipl: float | None = None  # normalised taxpoints, infrastructure and staff
    dignities: tuple[str, ...] = ()
    mandatory_service: str | None = None
    predecessors: tuple[str, ...] = ()  # TARMED codes
    sparte: str | None = None
    time_lies: int | None = None
    time_room: int | None = None
    changeover_time: int | None = None
    iak: str | None = None
    rules: tuple[Rule, ...] = ()


class Group(_Model):
    """A chapter or service group with the position codes that belong to it."""

    title: str
    codes: tuple[str, ...] = ()


class GeneralInterpretation(_Model):
    title: str
    text: str


class CatalogMeta(_Model):
    tariff_version: str
    technical_version: str
    source_file: str
    source_url: str
    sha256: str
    valid_from: str | None = None
    export_date: str | None = None


class Catalog(_Model):
    meta: CatalogMeta
    positions: tuple[Position, ...]
    chapters: dict[str, Group]
    service_groups: dict[str, Group]
    general_interpretations: dict[str, GeneralInterpretation] = {}

    _by_code: dict[str, Position] = PrivateAttr(default_factory=dict)
    _supplements: dict[str, frozenset[str]] = PrivateAttr(default_factory=dict)

    def model_post_init(self, context: object) -> None:
        self._by_code = {position.code: position for position in self.positions}
        supplements: dict[str, set[str]] = {}
        for position in self.positions:
            for main in self.main_services(position):
                supplements.setdefault(main, set()).add(position.code)
        self._supplements = {code: frozenset(codes) for code, codes in supplements.items()}

    def get(self, code: str) -> Position | None:
        return self._by_code.get(code)

    def has_code(self, code: str) -> bool:
        return code in self._by_code

    def resolve(self, ref: Ref) -> frozenset[str]:
        """Position codes a reference stands for. Unknown references resolve to nothing."""
        if ref.kind is RefKind.POSITION:
            return frozenset({ref.ref}) if ref.ref in self._by_code else frozenset()
        groups = self.chapters if ref.kind is RefKind.CHAPTER else self.service_groups
        group = groups.get(ref.ref)
        return frozenset(group.codes) if group else frozenset()

    def target_codes(self, rule: Rule) -> frozenset[str]:
        """All position codes a rule points at, with chapters and service groups expanded."""
        return frozenset().union(*(self.resolve(target) for target in rule.targets))

    def main_services(self, position: Position) -> frozenset[str]:
        """Main services of a supplement: column "Parent" and the "Zuschlag zu" rules (A-04)."""
        from_rules = (
            self.target_codes(rule)
            for rule in position.rules
            if rule.kind is RuleKind.SUPPLEMENT_TO
        )
        return frozenset(position.parents).union(*from_rules)

    def supplements(self, code: str) -> frozenset[str]:
        """Positions that name ``code`` as their main service."""
        return self._supplements.get(code, frozenset())


class FlatRate(_Model):
    """An outpatient flat rate (ambulante Pauschale). Code and title only."""

    code: str
    title: str
    chapter: str | None = None


class FlatRateMeta(_Model):
    version: str  # as printed in the file, e.g. "v1.1c"
    source_file: str
    source_url: str
    sha256: str


class FlatRateCatalog(_Model):
    """Codes of the flat-rate tariff, so that the rule check can tell them from unknown codes."""

    meta: FlatRateMeta
    flat_rates: tuple[FlatRate, ...]

    _by_code: dict[str, FlatRate] = PrivateAttr(default_factory=dict)

    def model_post_init(self, context: object) -> None:
        self._by_code = {flat_rate.code: flat_rate for flat_rate in self.flat_rates}

    def get(self, code: str) -> FlatRate | None:
        return self._by_code.get(code)

    def has_code(self, code: str) -> bool:
        return code in self._by_code


def dump_catalog(catalog: Catalog | FlatRateCatalog) -> str:
    """Serialise deterministically, so that a re-import is byte-identical."""
    return catalog.model_dump_json(indent=1, exclude_defaults=True) + "\n"


def catalog_path(technical_version: str, data_dir: Path = DEFAULT_DATA_DIR) -> Path:
    return data_dir / technical_version / CATALOG_FILENAME


def load_catalog(technical_version: str, data_dir: Path = DEFAULT_DATA_DIR) -> Catalog:
    """Load an imported catalogue by its technical version (tariff version and release)."""
    path = catalog_path(technical_version, data_dir)
    if not path.is_file():
        raise FileNotFoundError(
            f"No catalogue at {path}. Run: python -m tarifcheck.tariff_import --version <version>"
        )
    return Catalog.model_validate_json(path.read_text(encoding="utf-8"))


def load_flat_rates(
    technical_version: str, data_dir: Path = DEFAULT_DATA_DIR
) -> FlatRateCatalog | None:
    """Flat-rate codes imported with a TARDOC version, or None if that version has none."""
    path = data_dir / technical_version / FLAT_RATES_FILENAME
    if not path.is_file():
        return None
    return FlatRateCatalog.model_validate_json(path.read_text(encoding="utf-8"))
