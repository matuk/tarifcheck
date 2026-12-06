# Eval report: mode `claude`, catalogue 1.4c_260402

- Cases: 12 (10 with expected findings, 2 clean)
- Gold labels: `evals/gold_INT-*.json`
- Matching: (case, finding type, code)
- Precision 1.00, recall 1.00 (10 correct, 0 false positives, 0 missed)
- Result: PASSED (target: precision >= 0.85 and recall >= 0.90 per finding type, a positive and a negative case per type)
- Split: `dev` (`evals/splits.json`)
- Model: `claude-sonnet-5-5`
- Prompt: `doc_check_v1`
- Tokens: cache_creation_input_tokens 58010, cache_read_input_tokens 638110, input_tokens 17746, output_tokens 803

| Finding type | Precision | Recall | Correct | False positives | Missed | Positive cases | Negative cases |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `MISSING` | 1.00 | 1.00 | 3 | 0 | 0 | 3 | 9 |
| `UNSUPPORTED` | 1.00 | 1.00 | 3 | 0 | 0 | 3 | 9 |
| `QUANTITY` | 1.00 | 1.00 | 4 | 0 | 0 | 4 | 8 |

## Findings dropped by the guardrails

None. Every reported code is in the catalogue, every quote is verbatim.

## Cases without a usable answer

None.

## Findings that depend on an assumption

None.

## Error analysis per case

No deviations from the gold labels.
