# Eval report: mode `claude`, catalogue 1.4c_260402

- Cases: 24 (21 with expected findings, 3 clean)
- Gold labels: `evals/gold_INT-*.json`
- Matching: (case, finding type, code)
- Precision 0.95, recall 1.00 (21 correct, 1 false positives, 0 missed)
- Result: PASSED (target: precision >= 0.85 and recall >= 0.90 per finding type, a positive and a negative case per type)
- Split: `dev` (`evals/splits.json`)
- Model: `claude-haiku-5-5`
- Prompt: `doc_check_v1`
- Tokens: cache_creation_input_tokens 58010, cache_read_input_tokens 1334230, input_tokens 36336, output_tokens 8041
- Seconds per case: median 2.2, max 3.5

| Finding type | Precision | Recall | Correct | False positives | Missed | Positive cases | Negative cases |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `MISSING` | 1.00 | 1.00 | 6 | 0 | 0 | 6 | 18 |
| `UNSUPPORTED` | 1.00 | 1.00 | 8 | 0 | 0 | 8 | 16 |
| `QUANTITY` | 0.88 | 1.00 | 7 | 1 | 0 | 7 | 17 |

## Findings dropped by the guardrails

None. Every reported code is in the catalogue, every quote is verbatim.

## Cases without a usable answer

None.

## Findings that depend on an assumption

None.

## Recall per difficulty

| Difficulty | Cases | Expected | Correct | Recall | False positives |
| --- | --- | --- | --- | --- | --- |
| `clean` | 3 | 0 | 0 | n/a | 1 |
| `direct` | 2 | 1 | 1 | 1.00 | 0 |
| `exclusion` | 1 | 1 | 1 | 1.00 | 0 |
| `flat_rate` | 1 | 1 | 1 | 1.00 | 0 |
| `long_text` | 3 | 2 | 2 | 1.00 | 1 |
| `mixed` | 2 | 2 | 2 | 1.00 | 0 |
| `negation` | 5 | 4 | 4 | 1.00 | 1 |
| `not_mentioned` | 3 | 3 | 3 | 1.00 | 0 |
| `quantity` | 9 | 9 | 9 | 1.00 | 0 |
| `side` | 1 | 1 | 1 | 1.00 | 0 |
| `synonym` | 6 | 5 | 5 | 1.00 | 0 |

## Error analysis per case

- **INT03-01** (Langer Bericht, alles erfasst, geplante Leistung als Falle)
  - false positive: `QUANTITY` on `AA.00.0020`
