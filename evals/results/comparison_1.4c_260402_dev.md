# Comparison: split `dev`, catalogue 1.4c_260402

- Cases: 24
- Matching: (case, finding type, code)
- Each cell: precision / recall (correct of expected, false positives)

## Precision and recall per finding type

| Finding type | keyword-baseline v1 | claude-haiku-5-5 doc_check_v1 | claude-sonnet-5-5 doc_check_v1 |
| --- | --- | --- | --- |
| `MISSING` | 0.33 / 0.17 (1 of 6, 2 FP) | 1.00 / 1.00 (6 of 6, 0 FP) | 1.00 / 1.00 (6 of 6, 0 FP) |
| `UNSUPPORTED` | 1.00 / 0.25 (2 of 8, 0 FP) | 1.00 / 1.00 (8 of 8, 0 FP) | 1.00 / 1.00 (8 of 8, 0 FP) |
| `QUANTITY` | 0.67 / 0.29 (2 of 7, 1 FP) | 0.88 / 1.00 (7 of 7, 1 FP) | 1.00 / 1.00 (7 of 7, 0 FP) |
| **all** | 0.62 / 0.24 (5 of 21, 3 FP) | 0.95 / 1.00 (21 of 21, 1 FP) | 1.00 / 1.00 (21 of 21, 0 FP) |

## Target

| System | Target | Result |
| --- | --- | --- |
| keyword-baseline v1 | none, reference run | n/a |
| claude-haiku-5-5 doc_check_v1 | precision >= 0.85 and recall >= 0.90 per finding type, a positive and a negative case per type | met |
| claude-sonnet-5-5 doc_check_v1 | precision >= 0.85 and recall >= 0.90 per finding type, a positive and a negative case per type | met |

## Recall per difficulty

Each cell: recall (correct of expected), FP.

| Difficulty | Cases | keyword-baseline v1 | claude-haiku-5-5 doc_check_v1 | claude-sonnet-5-5 doc_check_v1 |
| --- | --- | --- | --- | --- |
| `clean` | 3 | n/a (0 of 0), 0 FP | n/a (0 of 0), 1 FP | n/a (0 of 0), 0 FP |
| `direct` | 2 | 0.00 (0 of 1), 0 FP | 1.00 (1 of 1), 0 FP | 1.00 (1 of 1), 0 FP |
| `exclusion` | 1 | 0.00 (0 of 1), 0 FP | 1.00 (1 of 1), 0 FP | 1.00 (1 of 1), 0 FP |
| `flat_rate` | 1 | 0.00 (0 of 1), 1 FP | 1.00 (1 of 1), 0 FP | 1.00 (1 of 1), 0 FP |
| `long_text` | 3 | 0.50 (1 of 2), 0 FP | 1.00 (2 of 2), 1 FP | 1.00 (2 of 2), 0 FP |
| `mixed` | 2 | 0.00 (0 of 2), 1 FP | 1.00 (2 of 2), 0 FP | 1.00 (2 of 2), 0 FP |
| `negation` | 5 | 0.00 (0 of 4), 0 FP | 1.00 (4 of 4), 1 FP | 1.00 (4 of 4), 0 FP |
| `not_mentioned` | 3 | 0.67 (2 of 3), 0 FP | 1.00 (3 of 3), 0 FP | 1.00 (3 of 3), 0 FP |
| `quantity` | 9 | 0.22 (2 of 9), 1 FP | 1.00 (9 of 9), 0 FP | 1.00 (9 of 9), 0 FP |
| `side` | 1 | 0.00 (0 of 1), 0 FP | 1.00 (1 of 1), 0 FP | 1.00 (1 of 1), 0 FP |
| `synonym` | 6 | 0.20 (1 of 5), 2 FP | 1.00 (5 of 5), 0 FP | 1.00 (5 of 5), 0 FP |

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
| claude-haiku-5-5 doc_check_v1 | 59524 | 93% | 335 | 2.2 | 3.5 |
| claude-sonnet-5-5 doc_check_v1 | 59524 | 93% | 93 | 1.8 | 3.3 |
