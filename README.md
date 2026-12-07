# tarifcheck

tarifcheck compares the clinical documentation of an outpatient case at a Swiss hospital with the services recorded for billing, and reports where the two disagree, with the passage of the documentation as evidence. A medical coder then confirms or rejects each finding.

It is a demo built for a job application. The tariff is real (TARDOC 1.4c, published by OAAT AG); the 82 cases are invented and contain no patient data. It is not a billing tool: findings are suggestions for review. This is a personal project, not affiliated with OAAT, SAP or Anthropic.

## The problem

Since 1 January 2026, outpatient services in Switzerland are billed with TARDOC, a catalogue of 1,388 single services, and with outpatient flat rates. Within one treatment a hospital bills either single services or a flat rate, never both, and many positions carry rules: quantity limits, exclusions, required main services, age and sex.

What was done, what was documented and what was billed drift apart. A forgotten position is lost revenue. A position that the documentation does not support, or that breaks a tariff rule, is rejected by the insurer. Coders check this by reading the report next to the billed lines, usually for a sample of cases only. From 2027 the tariff will change every year.

## What tarifcheck does

Two checks run on every case, and they are kept apart on purpose.

- **Rule check, no model.** Everything that can be expressed as a rule is code: unknown codes, quantity limits, exclusions, supplements without their main service, side, age, sex, flat rate next to single services. Every finding cites the catalogue line or the annex it rests on.
- **Documentation check, Claude.** Claude reads the German free text next to the billed lines and reports three things only: a service that is documented and not billed (`MISSING`), a billed service the text contradicts or never mentions (`UNSUPPORTED`), and a billed quantity that differs from the text (`QUANTITY`). Each finding carries a verbatim quote, and code discards any finding whose quote is not in the text or whose code is not in the catalogue.

The findings go to a review queue. Nothing is ever written to billing.

### One case

Case `INT03-11`, as the coder sees it. The documentation (case texts are German):

> Ambulanter Katarakt-Eingriff am linken Auge. Vor dem Eingriff kurze Konsultation zur Klärung letzter Fragen, Dauer der Konsultation 5 Minuten.

Billed: the flat rate `C02.15C` (cataract surgery), `AA.00.0010` (consultation, first 5 minutes) and 5 × `AA.00.0020` (each further minute).

| Check | Finding | Evidence |
| --- | --- | --- |
| Rules | `FLAT_RATE_MIX` on `C02.15C`: a flat rate is billed together with single services | Annex B (application modalities), section 6.1 |
| Claude | `QUANTITY` on `AA.00.0020`: 5 further minutes billed, 0 documented | quote «Dauer der Konsultation 5 Minuten» |

The second finding needs reading: five minutes in total are covered by the first position, so no further minute is documented.

![Case view of the review app: the documentation with the highlighted quote on the left, the billed services below it, and the two findings on the right](docs/img/review-case.png)

*The case in the review app. The marked passage carries the number of the finding it belongs to. The line above the second finding says that one finding reported by the model was dropped by the guardrails.*

The coder confirms, rejects or comments each finding. Every decision is one line in an append-only audit log.

![The same case after the second finding was confirmed with a comment](docs/img/review-decision.png)

*The same case after the coder confirmed the second finding with a comment.*

![Case list of the review app: one row per case with the number of findings from the rules and from Claude, open and decided](docs/img/review-list.png)

*The case list: findings per case from the rules and from Claude, and how many are still open.*

## Architecture

```mermaid
flowchart LR
    F["Case files<br/>(synthetic, German)"] --> S
    M["SAP-style mock<br/>MCP server, read-only"] -. "TARIFCHECK_SOURCE" .-> S
    S["Case source"] --> R["Rule check<br/>deterministic"]
    S --> D["Documentation check<br/>Claude, structured output"]
    T["TARDOC 1.4c<br/>imported, SHA-256 pinned"] --> R
    T -- "cached prompt block" --> D
    D --> G["Guardrails in code<br/>code in catalogue, quote verbatim"]
    R --> Q[("Review queue")]
    G --> Q
    Q --> A["Review app<br/>confirm, reject, comment"]
    A --> L[("Audit log<br/>append-only")]
    R --> E["Evals<br/>precision and recall per finding type"]
    G --> E
```

This is what is built. The target architecture in [`docs/architecture.md`](docs/architecture.md) (German) goes further: a tariff server over MCP and an agent loop for open tasks are designed there and not part of the demo.

## Results

All numbers are measured on synthetic cases with expected findings written and confirmed by a human. The report files are in [`evals/results/`](evals/results).

**Rule check:** precision 1.00 and recall 1.00 on all 82 cases, with a positive and a negative case for each of the 12 finding types. The import reads all 10,703 rule lines of the catalogue into a structured form.

**Documentation check,** test split, 24 cases, one run per system, same prompt for both models. Each cell is precision / recall.

| Finding type | Keyword baseline | Claude Haiku 5.5 | Claude Sonnet 5.5 |
| --- | --- | --- | --- |
| `MISSING` | 0.17 / 0.10 | 0.90 / 0.90 | 1.00 / 1.00 |
| `UNSUPPORTED` | 1.00 / 0.40 | 0.91 / 1.00 | 0.91 / 1.00 |
| `QUANTITY` | 1.00 / 0.62 | 1.00 / 0.88 | 1.00 / 0.88 |
| all types | 0.67 / 0.36 | 0.93 / 0.93 | 0.96 / 0.96 |

The keyword baseline matches the words of catalogue titles in the text. It finds 5 of the 12 expected findings in cases with a negation; both models find all 12.

What these numbers do and do not show:

- **The target was missed by one case.** The target is precision 0.85 and recall 0.90 for every finding type. `QUANTITY` recall is 0.88 (7 of 8) for both models. In case `INT03-21` a service is billed once per side and documented for one side only; the label expects `QUANTITY`, both models report `UNSUPPORTED`. It is the same problem under another name, and it is recorded as an open question rather than relabelled.
- **The set is small.** There are 8 to 10 expected findings per type on the test split, so one case moves recall by about 0.1. On the development split Sonnet reaches 1.00 / 1.00; Haiku reached 1.00 / 1.00 in one run and 0.95 / 1.00 in a later run with the same prompt, so results vary between runs.
- **The cases are not independent of the model.** They were drafted with a model of the same family and then reviewed by a human. Cases written by coders would be a harder test.
- **One label was corrected after a test run,** in favour of the model, and the correction is documented with its reason ([decision D-23](docs/decisions.md)).

**Cost and speed:** a request holds about 59,500 input tokens, of which 93% are read from the prompt cache, because the catalogue is the same for every case. Measured on the 24 cases of the development split, one case takes a median of 1.8 seconds with Sonnet (maximum 3.3) and 2.2 seconds with Haiku (maximum 3.5), against a target of 15 seconds. Haiku writes more than three times as many output tokens per case (335 against 93).

## Design decisions

The full list with reasons is in [`docs/decisions.md`](docs/decisions.md) (German).

- **Rules never involve a model.** A tariff rule is either broken or not; a deterministic check is exact, free and explainable. Claude is used only where text has to be understood.
- **Every rule has a source.** A rule without a catalogue line, general interpretation or annex section behind it is not implemented. Unclear readings are written down as open questions, not coded.
- **Structured output, not parsing.** Claude answers in a JSON schema (`client.messages.parse` with a pydantic model). Free text is never parsed.
- **Guardrails are code.** The prompt asks for verbatim quotes; code checks them. A finding with a code outside the catalogue, or a quote that is not in the text, is dropped and counted in the eval report.
- **The catalogue is a cached prompt block.** All 1,388 positions go into every request as one stable block, so Claude can only propose real codes and repeated requests are cheap.
- **No silent fallback.** A refused or truncated answer is a failed case, never "no findings".
- **Gold labels are written by a human, and prompts are tuned on the development split only.** The test split runs once per system for the final report of an intent.
- **The audit log is append-only.** A decision belongs to a finding by a hash of its content, so it cannot carry over to a finding that later changed.
- **The mock is labelled as a mock.** Every response of the SAP-style server says so, and the server has no tool that writes.

## What production would need

- **The official rule engine.** In production the rule check would run through OAAT's official TarifMatcher. tarifcheck implements a subset of the rules to show the split between rules and model, and Claude would only do the documentation check.
- **Confirmed interpretations.** The rule check rests on documented assumptions that a medical coder has not confirmed yet. A-01: "Nur kumulierbar mit" is read as an exhaustive list. A-02: where a prohibition and a permission stand on the same level of the rule hierarchy, the prohibition wins. Every finding that depends on an assumption is flagged. A-03 to A-07 and the open questions are in [`docs/open_questions.md`](docs/open_questions.md).
- **Rules over time.** Limits per time window ("at most twice in 90 days") need the patient's history and are out of scope.
- **A real integration.** Authentication, authorisation and a mapping from the hospital's billing schema. The clinical documentation would come from the clinical information system, not from the billing system.
- **Data protection.** Pseudonymisation before any model call, a decision on where data is processed, and a review under Swiss data protection law. The demo sends no patient data because it has none.
- **A larger eval set written by coders,** per tariff version, and agreement between coders on the labels.
- **Multi-user review** with a database instead of local files, and feedback from decisions into the evals.
- **Terms of use for the tariff data.** The catalogue is downloaded by a script and not redistributed here.

## Quickstart

Python 3.14.

```bash
pip install -e ".[dev,app,mcp]"
python -m tarifcheck.tariff_import --version 1.4c   # downloads the catalogue from OAAT, verifies SHA-256
pytest -q && ruff check .

streamlit run app/review.py                         # review app; shows a committed sample queue, no API key needed
python -m tarifcheck eval --mode rules              # rule eval
python -m tarifcheck eval --mode baseline --split test
python -m tarifcheck report --split test            # comparison of baseline and Claude runs
```

With credentials for the Claude API (`ANTHROPIC_API_KEY`):

```bash
python -m tarifcheck check data/cases/INT03-11.json --with-claude
python -m tarifcheck eval --mode claude --split dev
python -m tarifcheck queue --with-claude            # your own review queue
```

Through the SAP-style mock instead of files:

```bash
TARIFCHECK_SOURCE=sap_mock python -m tarifcheck check INT03-11
```

## How it was built

The project was written with Claude Code, one intent per session and per pull request: a written intent with acceptance criteria, then the eval cases, then the code, with a human gate at the plan, at the gold labels and at every merge. The intents are in [`intents/`](intents/README.md), the rules Claude Code works under in [`CLAUDE.md`](CLAUDE.md), the requirements in [`docs/PRD.md`](docs/PRD.md) (German). CI runs lint, tests, the rule eval and the baseline on every push and fails when committed results are stale.

## Reference

### Import the catalogue

```bash
pip install -e ".[dev]"                               # Python 3.14
python -m tarifcheck.tariff_import --version 1.4c     # download, verify SHA-256, convert
pytest -q && ruff check .
```

The import writes `data/tariff/1.4c_260402/catalog.json` and an `import_report.json` with the numbers of the run. It also downloads the catalogue of outpatient flat rates (Annex A1, v1.1c) and keeps only codes and titles in `flat_rates.json`, so that the rule check can tell a flat-rate code from an unknown code. All of this stays local and is ignored by git. The import stops if the checksum or the version printed in the file differs from [`data/tariff/sources.toml`](data/tariff/sources.toml). Use `--file <path>` to import a copy you already downloaded; it is verified the same way.

Tests run offline against a synthetic workbook with made-up `ZZ` positions. The checks on the real catalogue in `tests/test_real_catalog.py` run once it has been imported and are skipped otherwise.

### Rule check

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

### Documentation check with Claude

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

### Evals and comparison report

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

### Review app

```bash
pip install -e ".[app]"                      # adds Streamlit
streamlit run app/review.py                  # opens the app with the sample queue from the repository
python -m tarifcheck queue --with-claude     # optional: your own run (live calls), replaces the sample locally
```

The app is for a medical coder: German UI, one case per page. The case list shows the number of findings per case, from the rules and from Claude, and how many are still open. The case view shows the documentation with the quoted passages highlighted, the billed services with their catalogue titles, and the findings in two sections, rule check and documentation check. Each finding can be confirmed, rejected or commented.

The app computes nothing and calls no model. `queue` checks the cases and writes the findings to `review/queue.json`; the app reads that file. Until it exists, the app shows the committed sample [`data/review/sample_queue.json`](data/review/sample_queue.json): all 82 cases, checked by the rules and by `claude-sonnet-5-5` with prompt v1, so the app works without an API key. A case whose documentation check did not run is shown as "nicht geprüft", never as zero findings.

Every finding that enters the queue and every decision is one line in `audit/audit.jsonl`. The file is append-only: a changed decision adds a line, so the history stays. A decision belongs to a finding by a hash of its content, so it does not carry over when a later run produces a different finding. Your own queue and the audit log are local files and not part of the repository.

There is no login, no multi-user handling and no hosting. The app never writes to cases, gold labels or billing.

### SAP-style mock (MCP server)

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

#### Use it from Claude Code or Claude Desktop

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

#### Replacing the mock with a real system

Only [`src/tarifcheck/sources.py`](src/tarifcheck/sources.py) knows where cases come from. A real integration would add a source there, or put another MCP server with the same three tools in front of the hospital's system, for example an OData service published through SAP BTP and the Integration Suite. That needs what the mock leaves out: authentication, authorisation, pseudonymisation before any model call, and a mapping from the real billing schema. In a hospital the clinical documentation would come from the clinical information system, not from the billing system; the demo serves both through one interface.
