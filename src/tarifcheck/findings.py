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
    # Documentation check (Claude reads the free text, INT-01).
    MISSING = "MISSING"  # documented, not billed
    UNSUPPORTED = "UNSUPPORTED"  # billed, not supported by the documentation
    QUANTITY = "QUANTITY"  # billed and documented with different quantities


DOC_FINDING_TYPES = (FindingType.MISSING, FindingType.UNSUPPORTED, FindingType.QUANTITY)
RULE_FINDING_TYPES = tuple(kind for kind in FindingType if kind not in DOC_FINDING_TYPES)


class Evidence(StrEnum):
    QUOTE = "quote"  # a passage of the documentation, verified verbatim in code
    NOT_DOCUMENTED = "not_documented"  # UNSUPPORTED only: the service is not mentioned at all


class Finding(BaseModel):
    """One finding per case, type and code (decision D-16)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    case_id: str
    type: FindingType
    code: str
    related_codes: tuple[str, ...] = ()
    # Rule findings: where the rule comes from.
    rule_id: str | None = None  # catalogue rule (e.g. "AA.00.0010/2") or a rule of the engine
    rule_text: str | None = None  # the rule line as printed in the catalogue
    sources: tuple[str, ...] = ()  # catalogue row, general interpretation (GI-xx) or annex
    assumptions: tuple[str, ...] = ()  # A-xx from docs/open_questions.md
    # Documentation findings: the evidence and what produced it (decision D-18).
    evidence: Evidence | None = None
    quote: str | None = None  # verbatim from the documentation
    billed_quantity: int | None = None
    documented_quantity: int | None = None
    prompt_version: str | None = None
    model: str | None = None
    message: str  # German, for the reviewer
    catalog_version: str

    @property
    def key(self) -> tuple[str, str]:
        return (self.type.value, self.code)
