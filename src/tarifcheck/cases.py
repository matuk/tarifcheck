"""Synthetic outpatient cases: clinical documentation and the services recorded for billing.

One case is one session and one outpatient treatment (decision D-12). Cases carry the
patient's sex and completed age, never a date of birth (decision D-14).
"""

from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DEFAULT_CASES_DIR = Path("data/cases")

# Conversion used to compare an age with an age rule (open question A-07).
DAYS_PER_MONTH = 30
MONTHS_PER_YEAR = 12


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Side(StrEnum):
    LEFT = "L"
    RIGHT = "R"


class Difficulty(StrEnum):
    """What makes a case hard, for the eval report (intents/INT-03.md)."""

    CLEAN = "clean"  # documentation and billing agree; no finding expected
    DIRECT = "direct"  # the service is named in plain words
    NEGATION = "negation"  # waived, declined, postponed, planned, not performed
    SYNONYM = "synonym"  # paraphrase or abbreviation instead of the catalogue wording
    TYPO = "typo"  # typing error in the key term or in a code
    QUANTITY = "quantity"  # minutes, images, centimetres, counts
    NOT_MENTIONED = "not_mentioned"  # billed, absent from the documentation
    IMPLIED = "implied"  # the service follows from the text without being named
    LONG_TEXT = "long_text"  # a long report with several services
    EXCLUSION = "exclusion"  # cumulation rules
    FLAT_RATE = "flat_rate"  # flat rate next to single services
    DEPENDENCY = "dependency"  # supplement or reference service and its main service
    SIDE = "side"  # side required or counted per side
    PATIENT = "patient"  # sex or age of the patient
    UNKNOWN_CODE = "unknown_code"  # code outside the catalogue
    MIXED = "mixed"  # a rule finding and a documentation finding in one case


class PatientAge(_Model):
    """Completed age, e.g. 16 years and 12 days, or 2 months and 5 days."""

    years: int = Field(default=0, ge=0)
    months: int = Field(default=0, ge=0, lt=MONTHS_PER_YEAR)
    days: int = Field(default=0, ge=0, le=DAYS_PER_MONTH)

    @property
    def in_days(self) -> int:
        return (self.years * MONTHS_PER_YEAR + self.months) * DAYS_PER_MONTH + self.days


class Patient(_Model):
    sex: Literal["female", "male"]
    age: PatientAge


class ServiceItem(_Model):
    """A recorded service. A bilateral service is two items, one per side (GI-17)."""

    code: str
    quantity: int = Field(default=1, ge=1)
    side: Side | None = None


class Case(_Model):
    id: str
    focus: str  # what the case is about, in German
    difficulty: tuple[Difficulty, ...] = ()  # every repository case names at least one
    rule_types: tuple[str, ...] = ()  # finding types the case exercises, with or without finding
    patient: Patient
    documentation: str  # clinical documentation, German free text
    services: tuple[ServiceItem, ...]


def load_case(path: Path) -> Case:
    return Case.model_validate_json(path.read_text(encoding="utf-8"))


def load_cases(directory: Path = DEFAULT_CASES_DIR) -> list[Case]:
    """All cases of a directory, ordered by ID. Each file must be named after its case."""
    cases = []
    for path in sorted(directory.glob("*.json")):
        case = load_case(path)
        if case.id != path.stem:
            raise ValueError(f"{path}: case ID {case.id!r} differs from the file name")
        cases.append(case)
    return cases
