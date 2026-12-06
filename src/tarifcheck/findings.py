"""Findings: suggestions for review, never a statement about billing correctness."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class FindingType(StrEnum):
    # Rule check (deterministic, INT-02). See docs/tardoc-rule-model.md.
    UNKNOWN_CODE = "UNKNOWN_CODE"
    NOT_CUMULABLE = "NOT_CUMULABLE"
    ONLY_CUMULABLE = "ONLY_CUMULABLE"
    REFERENCE_MISSING = "REFERENCE_MISSING"
    SUPPLEMENT_WITHOUT_MAIN = "SUPPLEMENT_WITHOUT_MAIN"
    QUANTITY_SESSION = "QUANTITY_SESSION"
    QUANTITY_SIDE = "QUANTITY_SIDE"
    QUANTITY_MAIN_SERVICE = "QUANTITY_MAIN_SERVICE"
    SIDE_MISSING = "SIDE_MISSING"
    SEX = "SEX"
    AGE = "AGE"
    FLAT_RATE_MIX = "FLAT_RATE_MIX"


RULE_FINDING_TYPES = tuple(FindingType)


class Finding(BaseModel):
    """One finding per case, type and code (decision D-16)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    type: FindingType
    code: str
    related_codes: tuple[str, ...] = ()
    rule_id: str  # catalogue rule (e.g. "AA.00.0010/2") or a rule of the engine
    rule_text: str | None = None  # the rule line as printed in the catalogue
    sources: tuple[str, ...]  # catalogue row, general interpretation (GI-xx) or annex
    assumptions: tuple[str, ...] = ()  # A-xx from docs/open_questions.md
    message: str  # German, for the reviewer
    catalog_version: str

    @property
    def key(self) -> tuple[str, str]:
        return (self.type.value, self.code)
