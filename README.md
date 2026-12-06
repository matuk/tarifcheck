# tarifcheck

**Work in progress.** A demo of how Claude can help Swiss hospitals reconcile the clinical documentation of outpatient cases with the services recorded for billing under TARDOC.

- Requirements (German): [`docs/PRD.md`](docs/PRD.md)
- Architecture (German): [`docs/architecture.md`](docs/architecture.md)
- Build plan, one intent per pull request: [`intents/`](intents/README.md)
- Rules for Claude Code: [`CLAUDE.md`](CLAUDE.md)

Synthetic cases only, no patient data. The TARDOC catalogue (version 1.4c_260402) is published by OAAT AG. It is downloaded by a script and not included in this repository. This is a personal project, not affiliated with OAAT, SAP or Anthropic.

## Import the catalogue

```bash
pip install -e ".[dev]"                               # Python 3.14
python -m tarifcheck.tariff_import --version 1.4c     # download, verify SHA-256, convert
pytest -q && ruff check .
```

The import writes `data/tariff/1.4c_260402/catalog.json` and an `import_report.json` with the numbers of the run. It also downloads the catalogue of outpatient flat rates (Annex A1, v1.1c) and keeps only codes and titles in `flat_rates.json`, so that the rule check can tell a flat-rate code from an unknown code. All of this stays local and is ignored by git. The import stops if the checksum or the version printed in the file differs from [`data/tariff/sources.toml`](data/tariff/sources.toml). Use `--file <path>` to import a copy you already downloaded; it is verified the same way.

Tests run offline against a synthetic workbook with made-up `ZZ` positions. The checks on the real catalogue in `tests/test_real_catalog.py` run once it has been imported and are skipped otherwise.

## Rule check

```bash
python -m tarifcheck check data/cases/INT02-07.json   # findings of one case as JSON
python -m tarifcheck eval --mode rules                # compare with the gold labels, write the report
```

The rule check is deterministic and uses no language model. It reads the services recorded for a case (code, quantity, side) and the patient's sex and age, and reports:

| Finding type | Meaning |
| --- | --- |
| `UNKNOWN_CODE` | code is in neither the TARDOC catalogue nor the flat-rate catalogue |
| `NOT_CUMULABLE` | two services that the catalogue excludes within one session |
| `ONLY_CUMULABLE` | a service with "Nur kumulierbar mit" next to a service outside its list |
| `REFERENCE_MISSING` | a reference service (type R) without any of the services it refers to |
| `SUPPLEMENT_WITHOUT_MAIN` | a supplement without its main service |
| `QUANTITY_SESSION`, `QUANTITY_SIDE`, `QUANTITY_MAIN_SERVICE` | quantity limit exceeded |
| `SIDE_MISSING` | the catalogue requires the side, none is recorded |
| `SEX`, `AGE` | the service does not fit the patient |
| `FLAT_RATE_MIX` | a flat rate and single services within the same treatment |

Every finding names the catalogue row it rests on (for example `AA.00.0010/2`), the general interpretations it uses (GI-06, GI-15, GI-16, GI-17) and the assumptions it depends on. The assumptions are listed in [`docs/open_questions.md`](docs/open_questions.md) and can be switched in `RuleSettings`. Limits per time window, dignities and percentage supplements are out of scope. Findings are suggestions for review, not statements about billing correctness. In production the official OAAT tooling would do this part.

`eval --mode rules` exits with an error unless precision and recall are 1.0 and every finding type has a positive and a negative case. The synthetic cases are in [`data/cases/`](data/cases), the expected findings in `evals/gold_INT-xx.json` (one file per intent, written by a human), the report in [`evals/results/`](evals/results).

## Documentation check with Claude

```bash
python -m tarifcheck eval --mode claude --split dev          # live calls, one per case
python -m tarifcheck check data/cases/INT01-05.json --with-claude
```

Claude reads the German free text of a case next to the billed lines and reports three finding types. It never checks tariff rules.

| Finding type | Meaning |
| --- | --- |
| `MISSING` | a service is documented as performed, its code is not billed |
| `UNSUPPORTED` | a billed service that the documentation contradicts or does not mention |
| `QUANTITY` | a billed service that is documented with a different quantity |

The answer is a structured output bound to a JSON schema (`client.messages.parse` with a pydantic model); no free text is parsed. Nothing in the answer is trusted as is. Code drops a reported finding when its code is not in the catalogue, when its quote does not appear verbatim in the documentation (only whitespace is normalised), or when it contradicts the billed lines. `MISSING` and `QUANTITY` always carry a verified quote. `UNSUPPORTED` carries one when a passage speaks against the service; a billed service that the documentation does not mention at all is reported without a quote and marked `not_documented`. The eval report counts the dropped findings per reason.

The request holds the catalogue as one line per position (code, type, title, about 58,000 tokens) in a cached system block, followed by the versioned instructions from [`prompts/`](prompts). Patient data is not sent. Every finding records the prompt version and the model that answered.

Credentials come from the environment: run `ant auth login`, or set `ANTHROPIC_API_KEY`. The model is `claude-sonnet-5-5` unless `TARIFCHECK_MODEL` names another. Tests never call the API.

`eval --mode claude` needs `--split dev` or `--split test` ([`evals/splits.json`](evals/splits.json)) and passes when every finding type reaches precision 0.85 and recall 0.9. Prompts are improved on `dev` only; `test` runs once for the final report of an intent.

The full README follows with intent INT-06.
