# CLAUDE.md – tarifcheck

Project rules for Claude Code. Read this file at the start of every session.

## What this project is

tarifcheck is a **demo** for a job application. For outpatient cases at Swiss hospitals, it compares the clinical documentation with the services recorded for billing and reports deviations with a quote from the documentation as evidence. Context: TARDOC and outpatient flat rates (ambulante Pauschalen), in force since 2026.

- **Real tariff, synthetic cases.** The catalogue is the official TARDOC 1.4c (Annex A2, published by OAAT AG). The cases are invented, with no patient data.
- **Not a billing tool.** Findings are suggestions for review. The demo makes no claim of billing correctness.
- **Audience:** reviewers at an AI company. Code quality, evals and clear design decisions matter more than feature count.

## Sources of truth

Read these files before planning. They take precedence over your own assumptions.

| File | Contents |
| --- | --- |
| `docs/PRD.md` | Requirements with IDs (FR-xx, NFR-xx) |
| `intents/INT-xx.md` | One intent per file: purpose, acceptance criteria, non-goals |
| `docs/architecture.md` | Components, agent design, use cases |
| `docs/tardoc-rule-model.md` | How TARDOC rules are structured and which are in scope |
| `docs/decisions.md` | Decisions made so far (D-xx) |
| `docs/open_questions.md` | Open questions and the assumptions A-01, A-02 used until they are answered |
| `docs/development-process.md` | The Intent-Based Development process |
| `evals/gold_INT-xx.json` | Expected findings, one file per intent. **Written and changed only by a human.** |
| `data/tariff/SOURCES.md` | Source URL, version, download date and SHA-256 of every imported tariff file |

If an intent is ambiguous or contradicts the PRD, ask before writing code.

## How we work (Intent-Based Development)

1. **One intent per session.** The user names the intent, e.g. "INT-02".
2. **Plan first.** Write a short plan with files, steps, tests and the eval cases affected. Wait for approval.
3. **Evals before code.** If cases for the intent are missing, propose them in a separate step (the user writes the gold labels).
4. **Small steps.** After each step, run tests and lint. Never leave tests red.
5. **Wrap-up.** Write a short summary: what changed, test status, eval metrics before and after, open points. Reference the intent ID in the PR title and description.

**Definition of Done for an intent:** all acceptance criteria from `intents/INT-xx.md` are met and shown with numbers, `pytest` and `ruff` are green, the eval report is updated, and the README is updated if usage has changed.

## Architecture principles

- **Rules are deterministic.** Anything expressible as a rule (unknown codes, max quantities, requirements, exclusions, flat rate vs. single services) lives in `rules.py`, with no LLM involved.
- **Every rule has a source.** Each rule references its origin: a catalogue column, or a section of Annex B (application modalities) or Annex C (recording guidelines). Rules without a source are not implemented. Unclear interpretations go to `docs/open_questions.md`, not into code.
- **Versioned catalogue.** The tariff version including the technical release (e.g. `1.4c_260402`, as printed in the file) is a parameter and is stored with every finding.
- **Rule semantics** follow the catalogue's general interpretations: cumulation rules and quantity limits apply per session (GI-15), supplements (type Z) inherit the rules of their main service, rules scoped to a chapter or service group (Leistungsgruppe) are expanded to every position, and "pro Seite" requires a documented side (GI-17). Rules per time window (e.g. "per 90 days") are out of scope for the demo.
- **Pinned source file:** `Anhang_A2_Katalog_des_TARDOC_1.4c.xlsx`, version `1.4c_260402`, SHA-256 `df4961dd22e6983f0829dbc556092afdb8f86f129ff17e39ae0ca6bce95af256`. If the hash differs, the import stops.
- **Documented assumptions** (until a medical coder confirms them), each configurable and flagged on every finding that depends on it:
  - **A-01:** "Nur kumulierbar mit" is exhaustive. A reference service (type R) that lists its own "Kumulierbar mit" positions needs at least one of them in the session. Everywhere else "Kumulierbar mit" is a permission that only lifts a higher-level "Nicht kumulierbar mit".
  - **A-02:** the rank of rules follows GI-16 (chapter, subchapter, then position and service group; the lowest level wins). If a prohibition and a permission sit on the same level, the prohibition wins.
  - A-03 to A-07: see `docs/open_questions.md`. Version 2027 will bring many changes, so no hard-coded codes in the logic.
- **Claude only reads free text.** Claude reports only `MISSING`, `UNSUPPORTED` and `QUANTITY`, never rule violations.
- **Structured output:** always use structured outputs (`client.messages.parse` with a pydantic model as JSON schema, decision D-17). Never parse free-form text. Forced tool calls (`tool_choice`) are rejected by the default model.
- **Guardrails in code, not just in the prompt:**
  - Codes outside the active catalogue are discarded.
  - Quotes that don't appear verbatim in the documentation are discarded.
  - Finding without evidence = no finding. Only exception: `UNSUPPORTED` for a billed service the documentation does not mention at all, marked "nicht dokumentiert" (decision D-18).
- **Prompts are code.** They live in `prompts/` with a version number. Every change runs the eval before and after.
- **Data access through MCP.** Cases come either from files or from the SAP mock MCP server, selected via configuration (`TARIFCHECK_SOURCE=file|sap_mock`) in `sources.py`. The setting applies to `check`, `queue` and the review app; evals always read the case files.
- **Never write to billing.** The agent only writes to the review queue and the audit log.
- **Audit log** per finding: catalogue version, rule ID or prompt version, model, quote, human decision.

## Hard prohibitions

- No real patient data, not even anonymized. No real names, insurance numbers or dates of birth.
- No invented tariff codes or rules. Only codes from the imported catalogue version.
- Don't commit the original OAAT files or the full catalogue derived from them. The import script downloads them and checks the SHA-256. Until the terms of use are clarified, the repo contains only the script and the source reference.
- No SAP logos and no claim that the mock is an official SAP interface. Label it everywhere as "SAP-style mock, synthetic data".
- No API keys or `.env` files in the repo. Keys only via environment variables.
- Never change the gold files (`evals/gold_INT-xx.json`) to make tests or evals pass. Propose changes; the user decides.
- Don't tune prompts on the test split (see Evals).
- No new dependencies without asking.

## Language conventions

- **English:** code, identifiers, comments, docstrings, commit messages, README.
- **German:** everything in `docs/` and `intents/`, case data (documentation text), catalogue titles, finding messages, review web app UI. When you update `docs/` or `intents/`, write in German.
- Swiss German spelling: "ss" instead of "ß".

## Tech stack

- Python 3.14 (`requires-python = ">=3.14"`), `pydantic` v2, `anthropic` SDK, `mcp` Python SDK 2.x (`MCPServer`, the former FastMCP; `mcp.Client`) for the SAP mock, `streamlit` for the review app, `pytest`, `ruff`.
- Model via `TARIFCHECK_MODEL` (default `claude-sonnet-5-5`). Use prompt caching for the catalogue block.
- Tests run **offline**: the Claude client is mocked, and rule logic is tested against `tests/fixtures/mini_catalog.json`. The evals run against the real imported catalogue. Live Claude calls only in `eval --mode claude`.

## Target layout

```
data/tariff/SOURCES.md      source, version, SHA-256 (committed)
data/tariff/<version>/      imported catalogue as JSON (generated, in .gitignore)
src/tarifcheck/tariff_import.py   download + import of the OAAT Excel file
tests/fixtures/mini_catalog.json  small synthetic catalogue for unit tests
data/cases/                 synthetic cases (German)
evals/gold_INT-xx.json      expected findings, one file per intent (human only)
evals/proposals/            proposed gold labels for review, deleted once the human has written the gold file
evals/splits.json           dev/test split of case IDs
evals/results/              reports and metrics (.md, .json) per mode and model version, comparison reports
intents/INT-xx.md           intents
prompts/                    versioned prompts
src/tarifcheck/             rules, claude_checker, baseline, pipeline, evaluate, report, review, sources, cli
.github/workflows/ci.yml    lint, tests, rule eval, baseline and comparison report (no API key)
src/sap_mock_mcp/           MCP server: list_cases, get_case, get_service_items (read-only)
app/                        Streamlit review app (reads the queue, writes only the audit log)
review/queue.json           review queue (generated, in .gitignore)
data/review/sample_queue.json  committed sample queue for the app (D-34); regenerate after case or prompt changes
audit/audit.jsonl           append-only audit log (generated, in .gitignore)
tests/
docs/                       PRD, architecture, ADRs
```

## Commands

```bash
pip install -e ".[dev,app,mcp]"                         # app = Streamlit (review app), mcp = MCP SDK (SAP-style mock)
python -m tarifcheck.tariff_import --version 1.4c   # downloads and converts TARDOC and the flat-rate codes
pytest -q && ruff check .
python -m tarifcheck eval --mode rules              # offline, deterministic rule check
python -m tarifcheck eval --mode baseline --split dev   # keyword baseline, no API key
python -m tarifcheck eval --mode claude --split dev     # needs ANTHROPIC_API_KEY
python -m tarifcheck report --split dev                 # comparison of baseline and Claude runs
python -m tarifcheck queue [--with-claude]              # fill the review queue (Claude needs the key)
python -m sap_mock_mcp                              # start the SAP mock (stdio)
streamlit run app/review.py                         # review app
```

## Evals

- Metrics are matched on `(type, code)`: precision and recall per finding type, rules and documentation reported separately, keyword baseline vs. Claude.
- **Split:** improve prompts only on `dev`. `test` runs only for the final report of an intent.
- Every new rule and every finding type needs at least one positive and one negative case.
- Every case carries at least one `difficulty` tag; reports show recall per difficulty.
- After a change that affects rule or baseline results, rerun those evals and `report` and commit `evals/results/`; CI fails when they are stale.
- On errors, do an error analysis per case (false positives / missed) before changing the prompt.

## Privacy and IP

- The project is developed in the user's own time and on private devices.
- No content from employer systems or customer projects.
