"""Response shapes of the mock. Field names are generic OData style, invented for the demo.

Every response carries the mock label. Nothing here is copied from a real SAP service.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

NOTICE = "SAP-style mock, synthetic data. Not an SAP interface."


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class _Envelope(_Model):
    mock: Literal[True] = True
    notice: str = NOTICE


class CaseHeader(_Model):
    CaseID: str
    Subject: str
    ItemCount: int
    TariffVersion: str


class CaseList(_Envelope):
    """A page of case headers, like an OData collection with $top, $skip and $count."""

    count: int  # all cases, not only this page
    top: int
    skip: int
    value: tuple[CaseHeader, ...]


class PatientData(_Model):
    """Sex and completed age. The mock holds no name, number or date of birth."""

    Sex: Literal["female", "male"]
    AgeYears: int
    AgeMonths: int
    AgeDays: int


class CaseDetail(_Envelope):
    CaseID: str
    Subject: str
    TariffVersion: str
    Patient: PatientData
    Documentation: str  # clinical documentation, German free text


class ServiceItemRow(_Model):
    ItemNo: int
    TariffCode: str
    Quantity: int
    BodySide: Literal["L", "R"] | None = None


class ServiceItemList(_Envelope):
    CaseID: str
    value: tuple[ServiceItemRow, ...]
