from synthetic_workbook import FIXTURE_PATH

from tarifcheck.cases import Case
from tarifcheck.catalog import Catalog
from tarifcheck.findings import Evidence, Finding
from tarifcheck.findings import FindingType as T
from tarifcheck.pipeline import run_case

CATALOG = Catalog.model_validate_json(FIXTURE_PATH.read_text(encoding="utf-8"))
CASE = Case.model_validate(
    {
        "id": "P-1",
        "focus": "Test",
        "patient": {"sex": "female", "age": {"years": 40}},
        "documentation": "Synthetischer Testfall.",
        "services": [{"code": "ZZ.00.0010", "quantity": 2}],  # at most once per session
    }
)


def doc_checker(case: Case) -> list[Finding]:
    return [
        Finding(
            case_id=case.id,
            type=T.UNSUPPORTED,
            code="ZZ.00.0010",
            evidence=Evidence.NOT_DOCUMENTED,
            message="Test",
            catalog_version=CATALOG.meta.technical_version,
        )
    ]


def test_without_a_checker_only_the_rules_run():
    assert [f.type for f in run_case(CASE, CATALOG)] == [T.QUANTITY_SESSION]


def test_rule_findings_come_first_then_documentation_findings():
    findings = run_case(CASE, CATALOG, doc_checker=doc_checker)
    assert [f.type for f in findings] == [T.QUANTITY_SESSION, T.UNSUPPORTED]
    assert findings[0].rule_id and findings[1].rule_id is None
