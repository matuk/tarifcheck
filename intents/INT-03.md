# INT-03 Evaluations-Set und Bericht

| Feld | Wert |
| --- | --- |
| Status | Offen |
| Reihenfolge | 3 |
| Anforderungen | FR-05 |
| Voraussetzung | INT-01, INT-02 |
| Unterlagen | `docs/development-process.md` |

> *Als Entwickler will ich bei jeder Änderung an Prompt, Modell oder Katalog sehen, ob die Qualität steigt oder sinkt, damit ich Verbesserungen belegen kann statt sie zu behaupten.*

- **Abnahme:** Mindestens 30 synthetische Fälle auf Deutsch, jeder mit einer klaren Schwierigkeit: Verneinung, Synonym, Menge, Ausschluss, Pauschale, Tippfehler. Der Bericht zeigt Precision und Recall pro Befundtyp und vergleicht die Stichwort-Baseline mit Claude. Der Lauf ist offline in der CI möglich (Baseline), mit API-Schlüssel auch mit Claude.
- **Nicht-Ziel:** Keine echten Patientendaten, auch nicht anonymisiert.
