# Eval report: mode `claude`, catalogue 1.4c_260402

- Cases: 24 (20 with expected findings, 4 clean)
- Gold labels: `evals/gold_INT-*.json`
- Matching: (case, finding type, code)
- Precision 0.93, recall 0.93 (26 correct, 2 false positives, 2 missed)
- Result: FAILED (target: precision >= 0.85 and recall >= 0.90 per finding type, a positive and a negative case per type)
- Split: `test` (`evals/splits.json`)
- Model: `claude-haiku-5-5`
- Prompt: `doc_check_v1`
- Tokens: cache_creation_input_tokens 58010, cache_read_input_tokens 1334230, input_tokens 36073, output_tokens 10273

| Finding type | Precision | Recall | Correct | False positives | Missed | Positive cases | Negative cases |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `MISSING` | 0.90 | 0.90 | 9 | 1 | 1 | 8 | 16 |
| `UNSUPPORTED` | 0.91 | 1.00 | 10 | 1 | 0 | 8 | 16 |
| `QUANTITY` | 1.00 | 0.88 | 7 | 0 | 1 | 8 | 16 |

## Findings dropped by the guardrails

None. Every reported code is in the catalogue, every quote is verbatim.

## Cases without a usable answer

None.

## Findings that depend on an assumption

None.

## Recall per difficulty

| Difficulty | Cases | Expected | Correct | Recall | False positives |
| --- | --- | --- | --- | --- | --- |
| `clean` | 3 | 0 | 0 | n/a | 0 |
| `direct` | 1 | 2 | 2 | 1.00 | 0 |
| `exclusion` | 1 | 0 | 0 | n/a | 0 |
| `flat_rate` | 1 | 1 | 1 | 1.00 | 0 |
| `implied` | 1 | 1 | 1 | 1.00 | 0 |
| `long_text` | 3 | 4 | 3 | 0.75 | 0 |
| `mixed` | 2 | 1 | 1 | 1.00 | 0 |
| `negation` | 9 | 12 | 12 | 1.00 | 1 |
| `not_mentioned` | 3 | 5 | 5 | 1.00 | 0 |
| `quantity` | 10 | 13 | 11 | 0.85 | 2 |
| `side` | 1 | 1 | 0 | 0.00 | 1 |
| `synonym` | 4 | 8 | 7 | 0.88 | 0 |
| `typo` | 3 | 2 | 2 | 1.00 | 0 |

## Error analysis per case

- **INT01-11** (Verneinung als Falle, Gelenkinjektion ohne passende Tarifposition, Minuten stimmen nicht)
  - false positive: `MISSING` on `JX.30.0020`
- **INT03-14** (Langer Bericht: Langzeit-EKG angelegt und nicht erfasst, Minuten falsch)
  - missed: `MISSING` on `TK.00.0150`
- **INT03-21** (Schulter rechts zwei Aufnahmen, links eine: weitere Aufnahme für beide Seiten erfasst)
  - false positive: `UNSUPPORTED` on `GG.00.0250`
  - missed: `QUANTITY` on `GG.00.0250`
