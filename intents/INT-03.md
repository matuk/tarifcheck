# INT-03 Evaluations-Set und Bericht

| Feld | Wert |
| --- | --- |
| Status | Umgesetzt am 2026-12-06, PR https://github.com/matuk/tarifcheck/pull/4 |
| Reihenfolge | 3 |
| Anforderungen | FR-05 |
| Voraussetzung | INT-01, INT-02 |
| Unterlagen | `docs/development-process.md` |

> *Als Entwickler will ich bei jeder Änderung an Prompt, Modell oder Katalog sehen, ob die Qualität steigt oder sinkt, damit ich Verbesserungen belegen kann statt sie zu behaupten.*

- **Abnahme:** Mindestens 30 synthetische Fälle auf Deutsch, jeder mit einer klaren Schwierigkeit: Verneinung, Synonym, Menge, Ausschluss, Pauschale, Tippfehler. Der Bericht zeigt Precision und Recall pro Befundtyp und vergleicht die Stichwort-Baseline mit Claude. Der Lauf ist offline in der CI möglich (Baseline), mit API-Schlüssel auch mit Claude.
- **Nicht-Ziel:** Keine echten Patientendaten, auch nicht anonymisiert.

## Ergebnis

- **Fälle:** 82 synthetische Fälle, alle mit mindestens einer Schwierigkeit (`difficulty`, Entscheid D-24). Davon 48 für den Leistungsabgleich (24 `dev`, 24 `test`), 24 neu in diesem Intent (`INT03-01` bis `INT03-24`, Labels in `evals/gold_INT-03.json`).
- **Baseline:** `python -m tarifcheck eval --mode baseline --split <dev|test>` (Entscheid D-25), ohne API-Schlüssel.
- **Bericht:** `python -m tarifcheck report --split <dev|test>` schreibt `evals/results/comparison_1.4c_260402_<split>.md` mit Precision und Recall pro Befundtyp, Recall pro Schwierigkeit, verworfenen Befunden und Token pro Fall (Entscheid D-26).
- **CI:** `.github/workflows/ci.yml` (Entscheid D-27). Der Claude-Eval ist ein manueller Job mit Repository-Secret.

### Test-Split (24 Fälle, je ein Lauf pro System, Prompt `doc_check_v1` unverändert)

Jede Zelle: Precision / Recall.

| Befundtyp | Stichwort-Baseline v1 | `claude-haiku-5-5` | `claude-sonnet-5-5` |
| --- | --- | --- | --- |
| `MISSING` | 0,17 / 0,10 | 0,90 / 0,90 | 1,00 / 1,00 |
| `UNSUPPORTED` | 1,00 / 0,40 | 0,91 / 1,00 | 0,91 / 1,00 |
| `QUANTITY` | 1,00 / 0,62 | 1,00 / 0,88 | 1,00 / 0,88 |
| alle | 0,67 / 0,36 | 0,93 / 0,93 | 0,96 / 0,96 |

Auf dem Dev-Split erreichen beide Modelle 1,00 / 1,00 pro Befundtyp (Baseline gesamt 0,62 / 0,24).

### Fehleranalyse Test-Split

- **INT03-21 (beide Modelle):** `UNSUPPORTED` statt `QUANTITY` für GG.00.0250, das auf zwei Zeilen (rechts, links) erfasst ist. Gleicher Sachverhalt, anderer Befundtyp; zählt als ein verpasster und ein falscher Befund (offene Frage 11). Ohne diesen Fall wäre Sonnet fehlerfrei.
- **INT01-11 (Haiku):** meldet `MISSING` für JX.30.0020, eine Position aus dem Kapitel Nuklearmedizin (vgl. Entscheid D-23, offene Frage 10).
- **INT03-14 (Haiku):** das angelegte Holter-EKG (TK.00.0150) wird nicht als `MISSING` gemeldet.
- **Guardrails:** bei Sonnet ein Befund verworfen (`code_not_in_catalogue`), bei Haiku keiner.

### Offene Punkte

- Die Schwelle aus INT-01 (Recall >= 0,90 pro Befundtyp) ist auf dem erweiterten Test-Split für `QUANTITY` bei beiden Modellen knapp verfehlt (7 von 8), allein wegen INT03-21. Der Prompt wurde nach dem Testlauf nicht verändert.
- Trennschärfe und Grösse des Sets: offene Frage 12.
