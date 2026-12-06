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

The import writes `data/tariff/1.4c_260402/catalog.json` and an `import_report.json` with the numbers of the run. Both stay local and are ignored by git. The import stops if the checksum or the version printed in the file differs from [`data/tariff/sources.toml`](data/tariff/sources.toml). Use `--file <path>` to import a copy you already downloaded; it is verified the same way.

Tests run offline against a synthetic workbook with made-up `ZZ` positions. The checks on the real catalogue in `tests/test_real_catalog.py` run once it has been imported and are skipped otherwise.

The full README follows with intent INT-06.
