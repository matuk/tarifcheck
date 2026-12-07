# INT-00 TARDOC-Katalog importieren

| Feld | Wert |
| --- | --- |
| Status | Umgesetzt am 2026-12-05, PR https://github.com/matuk/tarifcheck/pull/1 |
| Reihenfolge | 0 |
| Anforderungen | FR-12 |
| Voraussetzung | – |
| Unterlagen | `docs/tardoc-rule-model.md`, `docs/decisions.md` (D-04 bis D-06) |

> *Als Entwickler will ich mit dem echten TARDOC 1.4c arbeiten, damit Befunde echte Tarifpositionen nennen und die Demo fachlich glaubwürdig ist.*

- **Abnahme:** Ein Import-Skript lädt Anhang A2 (TARDOC 1.4c) von der OAAT-Website und prüft die SHA-256-Prüfsumme. Es wandelt die Tabelle in ein versioniertes JSON um, mit Code, Titel, Taxpunkten und allen regelrelevanten Spalten. `data/tariff/SOURCES.md` hält Quelle, Version und Abrufdatum fest. Die Tarifversion ist ein Parameter, kein fester Wert im Code.
- **Regeln mit Quelle:** Es werden nur Regeln umgesetzt, die sich aus Katalogspalten oder aus Anhang B/C belegen lassen. Unklare Auslegungen kommen nach `docs/open_questions.md`.
- **Nutzungsrechte:** Die Originaldatei und der daraus erzeugte Gesamtkatalog werden nicht ins Repository übernommen, bis die Nutzungsbedingungen der OAAT geklärt sind. Das Repo enthält nur das Skript und die Quellenangabe.
- **Nicht-Ziele:** Die ambulanten Pauschalen (Anhang A1), den LKAAT und die Grouper-Logik importieren wir in der Demo nicht. Pauschalencodes in Testfällen gelten nur für die Regel «Pauschale oder Einzelleistung».
- **Risiko:** Für 2027 sind über 300 Anpassungen an TARDOC und Pauschalen beschlossen. Darum ist der Katalog versioniert, und das Eval-Set wird pro Version geführt.
- **Regelmodell:** Welche Regeltypen es gibt und welche in der Demo umgesetzt werden, steht in `docs/tardoc-rule-model.md`.
