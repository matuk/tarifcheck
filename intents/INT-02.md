# INT-02 Regelprüfung

| Feld | Wert |
| --- | --- |
| Status | Offen |
| Reihenfolge | 1 |
| Anforderungen | FR-02 |
| Voraussetzung | INT-00 |
| Unterlagen | `docs/tardoc-rule-model.md`, `docs/open_questions.md` |

> *Als Codierfachperson will ich, dass formale Tarifregeln automatisch und immer gleich geprüft werden, damit ich mich auf die inhaltlichen Fälle konzentrieren kann.*

- **Abnahme:** Alle Regeltypen, die in `docs/tardoc-rule-model.md` mit «In der Demo: Ja» markiert sind, werden erkannt: unbekannte Codes, «Nicht kumulierbar mit», «Nur kumulierbar mit», «Kumulierbar mit» (nach Annahme A-01), Mengenbegrenzungen pro Sitzung, pro Seite und pro Hauptleistung, Zuschlag ohne Hauptleistung, fehlende Seitenangabe sowie Geschlecht und Alter. Regeln auf Kapitel- und Leistungsgruppenebene werden auf die Positionen aufgelöst. Für Pauschalencodes in Testfällen gilt zusätzlich die Regel «Pauschale oder Einzelleistung». Precision und Recall sind 1,0 im Eval-Set. Jede Regel hat mindestens einen positiven und einen negativen Fall. Jeder Befund nennt die Regel-ID und ihre Quelle (Katalogzeile oder Generelle Interpretation, z. B. GI-15) und, falls zutreffend, die Annahme (A-01, A-02).
- **Nicht-Ziel:** Kein Sprachmodell in diesem Schritt.
