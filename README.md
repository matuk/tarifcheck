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

## Evals and comparison report

```bash
python -m tarifcheck eval --mode baseline --split test   # keyword baseline, no API key
python -m tarifcheck eval --mode claude --split test     # live calls
TARIFCHECK_MODEL=claude-haiku-5-5 python -m tarifcheck eval --mode claude --split test
python -m tarifcheck report --split test                 # builds the comparison from the result files
```

The documentation eval has 48 synthetic German cases, 24 in `dev` and 24 in `test`. Every case carries one or more difficulty tags (negation, synonym, typo, quantity, exclusion, flat rate, long text, mixed with a rule finding, clean, and others), and every report shows recall per difficulty.

The keyword baseline is the reference: it matches the words of catalogue titles in the documentation and knows nothing about negation, paraphrase or typing errors. Its findings pass the same guardrails as Claude's. It has no target.

Every run writes a report and a metrics file to [`evals/results/`](evals/results). `report` reads the metrics files of a split and writes `comparison_<catalogue>_<split>.md`, with precision and recall per finding type, recall per difficulty, guardrail drops and tokens per case for each system.

CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) downloads the catalogue with the import script, then runs lint, tests, the rule eval, the baseline and the comparison reports without an API key, and fails when the committed results are stale. The Claude eval is a manual job that uses a repository secret.

## Review app

```bash
pip install -e ".[app]"                      # adds Streamlit
streamlit run app/review.py                  # opens the app with the sample queue from the repository
python -m tarifcheck queue --with-claude     # optional: your own run (live calls), replaces the sample locally
```

The app is for a medical coder: German UI, one case per page. The case list shows the number of findings per case, from the rules and from Claude, and how many are still open. The case view shows the documentation with the quoted passages highlighted, the billed services with their catalogue titles, and the findings in two sections, rule check and documentation check. Each finding can be confirmed, rejected or commented.

The app computes nothing and calls no model. `queue` checks the cases and writes the findings to `review/queue.json`; the app reads that file. Until it exists, the app shows the committed sample [`data/review/sample_queue.json`](data/review/sample_queue.json): all 82 cases, checked by the rules and by `claude-sonnet-5-5` with prompt v1, so the app works without an API key. A case whose documentation check did not run is shown as "nicht geprüft", never as zero findings.

Every finding that enters the queue and every decision is one line in `audit/audit.jsonl`. The file is append-only: a changed decision adds a line, so the history stays. A decision belongs to a finding by a hash of its content, so it does not carry over when a later run produces a different finding. Your own queue and the audit log are local files and not part of the repository.

There is no login, no multi-user handling and no hosting. The app never writes to cases, gold labels or billing.

## SAP-style mock (MCP server)

```bash
pip install -e ".[mcp]"                                             # adds the MCP SDK
python -m sap_mock_mcp                                              # the server, stdio
TARIFCHECK_SOURCE=sap_mock python -m tarifcheck check INT03-12      # a case ID instead of a file
TARIFCHECK_SOURCE=sap_mock python -m tarifcheck queue
TARIFCHECK_SOURCE=sap_mock streamlit run app/review.py
```

**This is a mock with synthetic data. It is not an SAP interface and has no connection to SAP.** It shows that tarifcheck can read service data from a source system over the Model Context Protocol instead of from exported files.

The server offers three read-only tools and nothing that writes:

| Tool | Returns |
| --- | --- |
| `list_cases` | case headers, paged with `top` and `skip`, with the total count |
| `get_case` | header, sex and age of the patient, the documentation text, the tariff version |
| `get_service_items` | the billed lines: code, quantity, body side |

The response shapes are loosely modelled on an OData service; the field names are invented for the demo. Every response carries `"mock": true` and a notice. The mock serves the same 82 synthetic cases as the files, and a test proves that documentation, patient data, billed items and every rule finding are identical through both sources. It serves no eval knowledge: no difficulty tags, and a neutral subject instead of the case's `focus` text, which often names the expected finding. If the source states another tariff version than the active catalogue, the check stops.

`TARIFCHECK_SOURCE` (`file` by default, or `sap_mock`) applies to `check`, `queue` and the review app. The evals always read the case files.

### Use it from Claude Code or Claude Desktop

The same server works in any MCP client. Use the Python of the environment where tarifcheck is installed:

```bash
claude mcp add sap-mock -- /path/to/env/bin/python -m sap_mock_mcp
```

For Claude Desktop, add this to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "sap-mock": {
      "command": "/path/to/env/bin/python",
      "args": ["-m", "sap_mock_mcp"]
    }
  }
}
```

Then ask, for example, "List the cases of the SAP mock and show me the billed items of INT03-12."

### Replacing the mock with a real system

Only [`src/tarifcheck/sources.py`](src/tarifcheck/sources.py) knows where cases come from. A real integration would add a source there, or put another MCP server with the same three tools in front of the hospital's system, for example an OData service published through SAP BTP and the Integration Suite. That needs what the mock leaves out: authentication, authorisation, pseudonymisation before any model call, and a mapping from the real billing schema. In a hospital the clinical documentation would come from the clinical information system, not from the billing system; the demo serves both through one interface.

The full README follows with intent INT-06.
