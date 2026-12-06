# INT-01 Leistungsabgleich mit Claude

| Feld          | Wert                                                                   |
| ------------- | ---------------------------------------------------------------------- |
| Status        | Umgesetzt am 2026-12-06, PR https://github.com/matuk/tarifcheck/pull/3 |
| Reihenfolge   | 2                                                                      |
| Anforderungen | FR-01, FR-03, FR-04                                                    |
| Voraussetzung | INT-00, INT-02                                                         |
| Unterlagen    | `docs/architecture.md` (Betriebsart A)                                 |

> _Als Codierfachperson will ich für einen ambulanten Fall sehen, welche dokumentierten Leistungen fehlen, welche erfassten nicht belegt sind und wo die Menge nicht stimmt, jeweils mit wörtlichem Beleg, damit ich jeden Befund in unter einer Minute prüfen kann._

- **Abnahme:** Für MISSING, UNSUPPORTED und QUANTITY gilt Recall ≥ 0,9 und Precision ≥ 0,85. Jedes Zitat kommt wörtlich in der Dokumentation vor, das wird im Code geprüft. Es gibt null Codes ausserhalb des Katalogs. Die Ausgabe ist eine strukturierte Ausgabe mit JSON-Schema (Entscheid D-17), Freitext wird nie geparst. Ein Befund UNSUPPORTED ohne Zitat ist nur als «nicht dokumentiert» zulässig (Entscheid D-18).
- **Nicht-Ziele:** Keine Regelprüfung durch das Modell, keine medizinische Indikationsprüfung.

## Ergebnis

Prompt `doc_check_v1`, Modell `claude-sonnet-5-5`, Katalog 1.4c_260402. Berichte in `evals/results/`.

| Split | Fälle | MISSING (P / R)         | UNSUPPORTED (P / R) | QUANTITY (P / R) | Verworfen durch Guardrails |
| ----- | ----- | ----------------------- | ------------------- | ---------------- | -------------------------- |
| dev   | 12    | 1,00 / 1,00 (3 Befunde) | 1,00 / 1,00 (3)     | 1,00 / 1,00 (4)  | 0                          |
| test  | 12    | 1,00 / 1,00 (6)         | 1,00 / 1,00 (6)     | 1,00 / 1,00 (4)  | 0                          |

- Vorher: kein Dokumentationsabgleich, Recall 0.
- Der Prompt wurde nach dem ersten Dev-Lauf nicht verändert.
- Der erste Testlauf war wegen eines fehlerhaften Gold-Labels nicht bestanden (MISSING Recall 0,86); Korrektur und Begründung in Entscheid D-23.
- Die Fallzahlen sind klein (4 bis 6 erwartete Befunde pro Typ im Test). INT-03 erweitert das Eval-Set und ergänzt die Baseline.
