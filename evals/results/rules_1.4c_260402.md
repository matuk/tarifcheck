# Eval report: mode `rules`, catalogue 1.4c_260402

- Cases: 82 (27 with expected findings, 55 clean)
- Gold labels: `evals/gold_INT-*.json`
- Matching: (case, finding type, code)
- Precision 1.00, recall 1.00 (31 correct, 0 false positives, 0 missed)
- Result: PASSED (target: precision >= 1.00 and recall >= 1.00 per finding type, a positive and a negative case per type)

| Finding type | Precision | Recall | Correct | False positives | Missed | Positive cases | Negative cases |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `UNKNOWN_CODE` | 1.00 | 1.00 | 2 | 0 | 0 | 2 | 2 |
| `NOT_CUMULABLE` | 1.00 | 1.00 | 10 | 0 | 0 | 10 | 3 |
| `ONLY_CUMULABLE` | 1.00 | 1.00 | 4 | 0 | 0 | 3 | 4 |
| `REFERENCE_MISSING` | 1.00 | 1.00 | 1 | 0 | 0 | 1 | 1 |
| `SUPPLEMENT_WITHOUT_MAIN` | 1.00 | 1.00 | 1 | 0 | 0 | 1 | 3 |
| `QUANTITY_SESSION` | 1.00 | 1.00 | 3 | 0 | 0 | 3 | 5 |
| `QUANTITY_SIDE` | 1.00 | 1.00 | 1 | 0 | 0 | 1 | 2 |
| `QUANTITY_MAIN_SERVICE` | 1.00 | 1.00 | 1 | 0 | 0 | 1 | 1 |
| `SIDE_MISSING` | 1.00 | 1.00 | 2 | 0 | 0 | 2 | 2 |
| `SEX` | 1.00 | 1.00 | 1 | 0 | 0 | 1 | 1 |
| `AGE` | 1.00 | 1.00 | 2 | 0 | 0 | 2 | 7 |
| `FLAT_RATE_MIX` | 1.00 | 1.00 | 3 | 0 | 0 | 3 | 1 |

## Findings that depend on an assumption

| Assumption (docs/open_questions.md) | Findings |
| --- | --- |
| A-01 | 5 |
| A-02 | 1 |
| A-03 | 2 |
| A-07 | 2 |

## Recall per difficulty

| Difficulty | Cases | Expected | Correct | Recall | False positives |
| --- | --- | --- | --- | --- | --- |
| `clean` | 17 | 0 | 0 | n/a | 0 |
| `dependency` | 5 | 3 | 3 | 1.00 | 0 |
| `direct` | 4 | 0 | 0 | n/a | 0 |
| `exclusion` | 14 | 16 | 16 | 1.00 | 0 |
| `flat_rate` | 4 | 3 | 3 | 1.00 | 0 |
| `implied` | 1 | 0 | 0 | n/a | 0 |
| `long_text` | 6 | 0 | 0 | n/a | 0 |
| `mixed` | 4 | 4 | 4 | 1.00 | 0 |
| `negation` | 14 | 0 | 0 | n/a | 0 |
| `not_mentioned` | 6 | 2 | 2 | 1.00 | 0 |
| `patient` | 6 | 3 | 3 | 1.00 | 0 |
| `quantity` | 26 | 8 | 8 | 1.00 | 0 |
| `side` | 6 | 5 | 5 | 1.00 | 0 |
| `synonym` | 10 | 0 | 0 | n/a | 0 |
| `typo` | 4 | 1 | 1 | 1.00 | 0 |
| `unknown_code` | 2 | 2 | 2 | 1.00 | 0 |

## Error analysis per case

No deviations from the gold labels.
