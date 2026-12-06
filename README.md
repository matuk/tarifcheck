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
python -m tarifcheck eval --mode rules                # compare with evals/gold.json, write the report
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

`eval --mode rules` exits with an error unless precision and recall are 1.0 and every finding type has a positive and a negative case. The synthetic cases are in [`data/cases/`](data/cases), the expected findings in `evals/gold.json` (written by a human), the report in [`evals/results/`](evals/results).

The full README follows with intent INT-06.
