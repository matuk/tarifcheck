# Product Requirements Document – tarifcheck

Quelle: Design-Dokument «tarifcheck – Entwicklungsprozess, PRD und Agenten-Architektur», Stand 5. Dezember 2026.

# Kurzfassung

tarifcheck ist ein KI-Agent, der für Schweizer Spitäler die klinische Dokumentation ambulanter Fälle mit den erfassten Leistungen abgleicht und Abweichungen mit Belegzitat meldet. Die Bewerbungs-Demo nutzt den offiziellen TARDOC-Katalog 1.4c (Anhang A2, OAAT) und synthetische Fälle ohne Patientendaten. Sie ist so angelegt, dass sie später zu einem Produkt ausgebaut werden kann.

- **Warum:** Seit 1. Januar 2026 ersetzen TARDOC und ambulante Pauschalen den TARMED. Innerhalb einer Behandlung wird entweder nach Einzelleistungen oder nach Pauschale abgerechnet, nicht beides. Ab 2027 werden die Tarifstrukturen jährlich aktualisiert. Spitäler müssen deshalb laufend prüfen, ob Leistung, Dokumentation und Abrechnung zusammenpassen.
- **Wie entwickelt wird:** Mit Intent-Based Development. Jede Funktion beginnt mit einer schriftlichen Absicht und messbaren Abnahmekriterien. Danach kommt das Evaluations-Set, erst dann der Code. Claude Code setzt den Code in kleinen Schritten um, der Mensch prüft an jedem Gate.
- **Architekturprinzip:** Was sich als Regel formulieren lässt, prüft eine deterministische Regel-Engine. Claude kommt nur dort zum Einsatz, wo Freitext verstanden werden muss: Verneinungen, Synonyme, Mengen und Kontext.
- **Agentenprinzip:** Die Prüfung eines Einzelfalls ist ein fester Workflow. Echtes agentisches Vorgehen mit Tool-Schleife gibt es erst bei offenen Aufgaben, etwa der Folgenanalyse eines Tarif-Updates. Ein Mensch gibt jeden Befund frei, bevor er etwas verändert.

## 1. Problem

Zwischen erbrachter, dokumentierter und abgerechneter Leistung entstehen in Spitälern Lücken. Vergessene Positionen kosten Ertrag. Nicht belegte oder regelwidrige Positionen führen zu Rückweisungen durch Versicherer und zu Reputationsrisiken. Mit dem neuen ambulanten Tarifsystem und den jährlichen Updates steigt der Prüfaufwand. Die Codierung prüft heute meist nur Stichproben.

## 2. Nutzer

| Rolle | Ziel | Wichtigste Erwartung an tarifcheck |
| --- | --- | --- |
| Codierfachperson / Leistungserfassung | Fall korrekt und vollständig abrechnen | Klare Befunde mit Beleg, schnell bestätigen oder verwerfen |
| Leitung Medizincontrolling | Ertrag sichern, Rückweisungen senken | Muster über viele Fälle und Kliniken, messbarer Nutzen |
| Ärztin / Arzt | Wenig Zusatzaufwand | Nur gezielte, kurze Rückfragen |
| IT, Datenschutz | Sicherer Betrieb | Pseudonymisierung, Nachvollziehbarkeit, Datenresidenz |

## 3. Ziele und Nicht-Ziele

Ziele:

- Fehlende, nicht belegte und mengenmässig falsche Positionen vor der Fakturierung erkennen.
- Jeden Befund mit Beleg aus der Dokumentation und mit der verletzten Regel begründen.
- Die Qualität messbar machen, mit einem Evaluations-Set pro Tarifversion.

Nicht-Ziele:

- Keine automatische Änderung der Abrechnung. Der Mensch entscheidet.
- Keine medizinische Beurteilung, ob eine Leistung indiziert war.
- Kein Ersatz für das KIS oder die Abrechnungssoftware.
- Stationäre Fälle (SwissDRG) sind in Stufe 1 nicht enthalten.

## 4. Ausbaustufen

| Stufe | Inhalt | Daten |
| --- | --- | --- |
| Demo (Bewerbung) | Einzelfallprüfung, Regel-Engine, Evaluations-Set, Review-Web-App, SAP-Mock als MCP-Server | Synthetische Fälle, echter TARDOC 1.4c |
| MVP (Pilotspital) | Review-Oberfläche, Rückfrage an Ärzte, echter Katalog, Batch-Prüfung | Pseudonymisierte Echtdaten im Spital |
| Produkt | Folgenanalyse von Tarif-Updates, Monitoring, Integration in KIS und SAP | Mehrere Spitäler |

## 5. Funktionale Anforderungen

| ID | Anforderung | Stufe | Intent |
| --- | --- | --- | --- |
| FR-01 | Einen Fall einlesen: Dokumentation (Freitext) und erfasste Leistungen (Code, Menge) | Demo | INT-01 |
| FR-02 | Regelprüfung: unbekannte Codes, Höchstmengen, Abhängigkeiten, Ausschlüsse, Pauschale gegen Einzelleistung | Demo | INT-02 |
| FR-03 | Dokumentationsprüfung: MISSING, UNSUPPORTED, QUANTITY, jeweils mit wörtlichem Zitat | Demo | INT-01 |
| FR-04 | Nur Codes aus der aktiven Katalogversion vorschlagen | Demo | INT-01 |
| FR-05 | Evaluationslauf mit Precision und Recall pro Befundtyp und Bericht pro Modellversion | Demo | INT-03 |
| FR-06 | Review: Befund bestätigen, verwerfen oder kommentieren. Entscheid wird protokolliert | Demo (vorgezogen) | INT-04 |
| FR-07 | Entwurf einer Rückfrage an die behandelnde Ärztin bei unklarer Dokumentation | MVP | noch kein Intent |
| FR-08 | Batch-Prüfung aller Fälle eines Tages mit Priorisierung nach Ertragswirkung | MVP | noch kein Intent |
| FR-09 | Fragen zum Tarif mit Quellenangabe beantworten (Tarif-Assistent) | MVP | noch kein Intent |
| FR-10 | Folgenanalyse: Welche Regeln, Codes und Fälle ändern sich mit einer neuen Tarifversion? | Produkt | noch kein Intent |
| FR-11 | Fälle und Leistungspositionen über einen MCP-Server lesen, der eine SAP-Leistungsdaten-Schnittstelle simuliert (nur Lesezugriff, synthetische Daten) | Demo | INT-05 |
| FR-12 | TARDOC-Katalog (Anhang A2) versioniert importieren, mit fixierter Prüfsumme und aufgelösten Kapitel- und Leistungsgruppenregeln | Demo | INT-00 |

## 6. Nicht-funktionale Anforderungen

| ID | Anforderung |
| --- | --- |
| NFR-01 | Datenschutz: In der Demo nur synthetische Fälle. Ab MVP werden die Daten vor dem Modellaufruf pseudonymisiert. Betrieb und Datenflüsse müssen dem Schweizer Datenschutzgesetz (nDSG) und den Vorgaben des Spitals entsprechen. Wo die Daten verarbeitet werden, ist vor dem Pilot zu klären. |
| NFR-02 | Nachvollziehbarkeit: Für jeden Befund werden Katalogversion, Regel oder Prompt-Version, Modell und Zitat gespeichert (Audit-Log). |
| NFR-03 | Qualität: Ziele für die Demo sind Regeln mit Precision und Recall von 1,0 und eine Dokumentationsprüfung mit Recall ≥ 0,9 und Precision ≥ 0,85. |
| NFR-04 | Antwortzeit: unter 15 Sekunden pro Fall in der Einzelprüfung. Batch-Läufe dürfen asynchron sein. |
| NFR-05 | Kosten: Kosten pro geprüftem Fall messen. Den Katalog über Prompt-Caching wiederverwenden. |
| NFR-06 | Austauschbarkeit: Modell, Katalogversion und Quellsystem sind konfigurierbar. |

## 7. Erfolgsmessung

- **Qualität:** Precision und Recall pro Befundtyp im Eval-Set, ab MVP zusätzlich die Bestätigungsquote durch die Codierung.
- **Nutzen:** Wiederhergestellter Ertrag in CHF pro 1'000 Fälle. Ziel: weniger Rückweisungen durch Versicherer. Basiswerte werden im Pilot erhoben.
- **Akzeptanz:** Prüfzeit pro Befund. Anteil der Befunde, die die Codierung als «hilfreich» markiert.

## 8. Annahmen und Risiken

| Risiko | Gegenmassnahme |
| --- | --- |
| Das Modell erfindet Codes oder Belege | Katalog-Guardrail und Zitatprüfung im Code. Was nicht im Text steht, wird verworfen |
| Zu viele Fehlalarme, die Codierung ignoriert das Tool | Precision vor Recall priorisieren, Konfidenz anzeigen, Schwellwerte pro Befundtyp |
| Tarifdaten ändern sich jährlich | Versionierter Katalog, Eval-Set pro Version, Folgenanalyse (FR-10) |
| Datenschutz verhindert den Pilot | Früh mit dem Datenschutz klären, Pseudonymisierung, minimale Daten im Prompt |
| IP-Konflikt mit dem Arbeitgeber | Nebentätigkeit und IP-Rechte vor Veröffentlichung klären, nur private Geräte und eigene Zeit verwenden |
