# Comparison: split `test`, catalogue 1.4c_260402

- Cases: 24
- Matching: (case, finding type, code)
- Each cell: precision / recall (correct of expected, false positives)

## Precision and recall per finding type

| Finding type | keyword-baseline v1 | claude-haiku-5-5 doc_check_v1 | claude-sonnet-5-5 doc_check_v1 |
| --- | --- | --- | --- |
| `MISSING` | 0.17 / 0.10 (1 of 10, 5 FP) | 0.90 / 0.90 (9 of 10, 1 FP) | 1.00 / 1.00 (10 of 10, 0 FP) |
| `UNSUPPORTED` | 1.00 / 0.40 (4 of 10, 0 FP) | 0.91 / 1.00 (10 of 10, 1 FP) | 0.91 / 1.00 (10 of 10, 1 FP) |
| `QUANTITY` | 1.00 / 0.62 (5 of 8, 0 FP) | 1.00 / 0.88 (7 of 8, 0 FP) | 1.00 / 0.88 (7 of 8, 0 FP) |
| **all** | 0.67 / 0.36 (10 of 28, 5 FP) | 0.93 / 0.93 (26 of 28, 2 FP) | 0.96 / 0.96 (27 of 28, 1 FP) |

## Target

| System | Target | Result |
| --- | --- | --- |
| keyword-baseline v1 | none, reference run | n/a |
| claude-haiku-5-5 doc_check_v1 | precision >= 0.85 and recall >= 0.90 per finding type, a positive and a negative case per type | not met |
| claude-sonnet-5-5 doc_check_v1 | precision >= 0.85 and recall >= 0.90 per finding type, a positive and a negative case per type | not met |

## Recall per difficulty

Each cell: recall (correct of expected), FP.

| Difficulty | Cases | keyword-baseline v1 | claude-haiku-5-5 doc_check_v1 | claude-sonnet-5-5 doc_check_v1 |
| --- | --- | --- | --- | --- |
| `clean` | 3 | n/a (0 of 0), 3 FP | n/a (0 of 0), 0 FP | n/a (0 of 0), 0 FP |
| `direct` | 1 | 0.50 (1 of 2), 0 FP | 1.00 (2 of 2), 0 FP | 1.00 (2 of 2), 0 FP |
| `exclusion` | 1 | n/a (0 of 0), 0 FP | n/a (0 of 0), 0 FP | n/a (0 of 0), 0 FP |
| `flat_rate` | 1 | 1.00 (1 of 1), 0 FP | 1.00 (1 of 1), 0 FP | 1.00 (1 of 1), 0 FP |
| `implied` | 1 | 0.00 (0 of 1), 0 FP | 1.00 (1 of 1), 0 FP | 1.00 (1 of 1), 0 FP |
| `long_text` | 3 | 0.50 (2 of 4), 4 FP | 0.75 (3 of 4), 0 FP | 1.00 (4 of 4), 0 FP |
| `mixed` | 2 | 1.00 (1 of 1), 0 FP | 1.00 (1 of 1), 0 FP | 1.00 (1 of 1), 0 FP |
| `negation` | 9 | 0.42 (5 of 12), 4 FP | 1.00 (12 of 12), 1 FP | 1.00 (12 of 12), 0 FP |
| `not_mentioned` | 3 | 0.80 (4 of 5), 0 FP | 1.00 (5 of 5), 0 FP | 1.00 (5 of 5), 0 FP |
| `quantity` | 10 | 0.38 (5 of 13), 2 FP | 0.85 (11 of 13), 2 FP | 0.92 (12 of 13), 1 FP |
| `side` | 1 | 0.00 (0 of 1), 0 FP | 0.00 (0 of 1), 1 FP | 0.00 (0 of 1), 1 FP |
| `synonym` | 4 | 0.25 (2 of 8), 1 FP | 0.88 (7 of 8), 0 FP | 1.00 (8 of 8), 0 FP |
| `typo` | 3 | 0.00 (0 of 2), 0 FP | 1.00 (2 of 2), 0 FP | 1.00 (2 of 2), 0 FP |

## Guardrails and failed cases

| System | Findings dropped by the guardrails | Failed cases |
| --- | --- | --- |
| keyword-baseline v1 | `quantity_not_different` 21 | 0 |
| claude-haiku-5-5 doc_check_v1 | none | 0 |
| claude-sonnet-5-5 doc_check_v1 | `code_not_in_catalogue` 1 | 0 |

## Tokens and response time per case

Seconds are wall-clock time per case; n/a: the run was not timed.

| System | Input tokens | Read from cache | Output tokens | Seconds (median) | Seconds (max) |
| --- | --- | --- | --- | --- | --- |
| claude-haiku-5-5 doc_check_v1 | 59513 | 93% | 428 | n/a | n/a |
| claude-sonnet-5-5 doc_check_v1 | 59513 | 93% | 107 | n/a | n/a |
