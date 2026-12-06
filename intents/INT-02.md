# INT-02 Regelprüfung

| Feld          | Wert                                                                             |
| ------------- | -------------------------------------------------------------------------------- |
| Status        | Umgesetzt am 2026-12-06, Pull Request https://github.com/matuk/tarifcheck/pull/2 |
| Reihenfolge   | 1                                                                                |
| Anforderungen | FR-02                                                                            |
| Voraussetzung | INT-00                                                                           |
| Unterlagen    | `docs/tardoc-rule-model.md`, `docs/open_questions.md`                            |

> _Als Codierfachperson will ich, dass formale Tarifregeln automatisch und immer gleich geprüft werden, damit ich mich auf die inhaltlichen Fälle konzentrieren kann._

- **Abnahme:** Alle Regeltypen, die in `docs/tardoc-rule-model.md` mit «In der Demo: Ja» markiert sind, werden erkannt: unbekannte Codes, «Nicht kumulierbar mit», «Nur kumulierbar mit», «Kumulierbar mit» (nach Annahme A-01), Mengenbegrenzungen pro Sitzung, pro Seite und pro Hauptleistung, Zuschlag ohne Hauptleistung, fehlende Seitenangabe sowie Geschlecht und Alter. Regeln auf Kapitel- und Leistungsgruppenebene werden auf die Positionen aufgelöst. Für Pauschalencodes in Testfällen gilt zusätzlich die Regel «Pauschale oder Einzelleistung». Precision und Recall sind 1,0 im Eval-Set. Jede Regel hat mindestens einen positiven und einen negativen Fall. Jeder Befund nennt die Regel-ID und ihre Quelle (Katalogzeile oder Generelle Interpretation, z. B. GI-15) und, falls zutreffend, die Annahme (A-01, A-02).
- **Nicht-Ziel:** Kein Sprachmodell in diesem Schritt.

## Ergebnis (2026-12-06)

- Eval-Lauf `python -m tarifcheck eval --mode rules` auf 34 synthetischen Fällen mit Katalog 1.4c_260402: Precision 1,00 und Recall 1,00 (27 erwartete Befunde, 0 Fehlalarme, 0 verpasst). Vorher, ohne Regel-Engine: Recall 0,00. Bericht: `evals/results/rules_1.4c_260402.md`.
- Alle 12 Befundtypen haben mindestens einen positiven und einen negativen Fall.
- Jeder Befund nennt Regel-ID, Quelle und Annahme. 10 der 27 Befunde hängen von einer Annahme ab (A-01: 5, A-02: 1, A-03: 2, A-07: 2).
- Annahme A-01 wurde enger gefasst (Entscheid D-15). Die Pauschalencodes stammen aus Anhang A1 v1.1c (Entscheid D-13), die Regel «Pauschale oder Einzelleistung» aus Anhang B, Ziff. 6.1 Abs. 1.
- Offen: Annahmen A-01 bis A-08 mit einer Codierfachperson klären, insbesondere die Lesart der Altersgrenzen (A-07, AD-06) und «pro Hauptleistung» bei Referenzleistungen (A-06).
