# Eval report: mode `claude`, catalogue 1.4c_260402

- Cases: 12 (10 with expected findings, 2 clean)
- Gold labels: `evals/gold_INT-*.json`
- Matching: (case, finding type, code)
- Precision 1.00, recall 1.00 (16 correct, 0 false positives, 0 missed)
- Result: PASSED (target: precision >= 0.85 and recall >= 0.90 per finding type, a positive and a negative case per type)
- Split: `test` (`evals/splits.json`)
- Model: `claude-sonnet-5-5`
- Prompt: `doc_check_v1`
- Tokens: cache_creation_input_tokens 0, cache_read_input_tokens 696120, input_tokens 17545, output_tokens 1389

| Finding type | Precision | Recall | Correct | False positives | Missed | Positive cases | Negative cases |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `MISSING` | 1.00 | 1.00 | 6 | 0 | 0 | 4 | 8 |
| `UNSUPPORTED` | 1.00 | 1.00 | 6 | 0 | 0 | 4 | 8 |
| `QUANTITY` | 1.00 | 1.00 | 4 | 0 | 0 | 4 | 8 |

## Findings dropped by the guardrails

None. Every reported code is in the catalogue, every quote is verbatim.

## Cases without a usable answer

None.

## Findings that depend on an assumption

None.

## Error analysis per case

No deviations from the gold labels.
