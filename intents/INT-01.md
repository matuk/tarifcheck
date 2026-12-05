# INT-01 Leistungsabgleich mit Claude

| Feld | Wert |
| --- | --- |
| Status | Offen |
| Reihenfolge | 2 |
| Anforderungen | FR-01, FR-03, FR-04 |
| Voraussetzung | INT-00, INT-02 |
| Unterlagen | `docs/architecture.md` (Betriebsart A) |

> *Als Codierfachperson will ich für einen ambulanten Fall sehen, welche dokumentierten Leistungen fehlen, welche erfassten nicht belegt sind und wo die Menge nicht stimmt, jeweils mit wörtlichem Beleg, damit ich jeden Befund in unter einer Minute prüfen kann.*

- **Abnahme:** Für MISSING, UNSUPPORTED und QUANTITY gilt Recall ≥ 0,9 und Precision ≥ 0,85. Jedes Zitat kommt wörtlich in der Dokumentation vor, das wird im Code geprüft. Es gibt null Codes ausserhalb des Katalogs. Die Ausgabe erfolgt über einen erzwungenen Tool-Aufruf mit JSON-Schema.
- **Nicht-Ziele:** Keine Regelprüfung durch das Modell, keine medizinische Indikationsprüfung.
