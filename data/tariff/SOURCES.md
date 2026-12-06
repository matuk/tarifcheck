# Tariff sources

| File | Version | Source | SHA-256 | Checked |
| --- | --- | --- | --- | --- |
| `Anhang_A2_Katalog_des_TARDOC_1.4c.xlsx` | TARDOC 1.4c_260402 | [OAAT AG](https://oaat-otma.ch/fileadmin/redaktion/dokumente/DE/Gesamt-Tarifsystem/Vertraege_und_Anhaenge/Anhang_A2_Katalog_des_TARDOC_1.4c.xlsx) | `df4961dd22e6983f0829dbc556092afdb8f86f129ff17e39ae0ca6bce95af256` | 2026-12-05 |
| `Anhang_A1_Katalog_der_Ambulanten_Pauschalen_v1.1c.xlsx` | Ambulante Pauschalen v1.1c | [OAAT AG](https://oaat-otma.ch/fileadmin/redaktion/dokumente/DE/Gesamt-Tarifsystem/Vertraege_und_Anhaenge/Anhang_A1_Katalog_der_Ambulanten_Pauschalen_v1.1c.xlsx) | `72371deebdbd3b090a5f45b59142933a27f3dbc6e6a45e6eaee36b143ddfea2a` | 2026-12-06 |

The original files and the catalogues derived from them are not part of this repository (decision D-05).
Run `python -m tarifcheck.tariff_import --version 1.4c` to download and convert them locally. From the flat-rate catalogue only codes and titles are imported (decision D-13).

## Rules that are not printed in a catalogue file

Cited by the rule check, not imported.

| Rule | Source | Checked |
| --- | --- | --- |
| Flat rate or single services, never both within one outpatient treatment | [Anhang B, Anwendungsmodalitäten](https://oaat-otma.ch/fileadmin/redaktion/dokumente/DE/Gesamt-Tarifsystem/Vertraege_und_Anhaenge/250430_AnhangB_Anwendungsmodalitaeten.pdf), Ziff. 6.1 Abs. 1 (valid from 2026-01-01) | 2026-12-06 |
