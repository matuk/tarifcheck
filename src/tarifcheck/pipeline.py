"""Check of one case: the deterministic rule check, then the documentation check.

The two parts are independent. The rule check never calls a model, and the
documentation check never reports a rule violation.
"""

from collections.abc import Callable

from tarifcheck.cases import Case
from tarifcheck.catalog import Catalog, FlatRateCatalog
from tarifcheck.findings import Finding
from tarifcheck.rules import check_case

type DocChecker = Callable[[Case], list[Finding]]


def run_case(
    case: Case,
    catalog: Catalog,
    flat_rates: FlatRateCatalog | None = None,
    doc_checker: DocChecker | None = None,
) -> list[Finding]:
    """Rule findings first, then documentation findings. Without a checker: rules only."""
    findings = check_case(case, catalog, flat_rates)
    if doc_checker is not None:
        findings += doc_checker(case)
    return findings
