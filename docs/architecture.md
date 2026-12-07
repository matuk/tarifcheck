# Architektur und Agent – tarifcheck

Quelle: Design-Dokument «tarifcheck – Entwicklungsprozess, PRD und Agenten-Architektur», Stand 5. Dezember 2026.

## Architekturvorschlag

Der Agent-Service ist das Zentrum. Er holt Fälle aus dem Fall-Store und Tarifwissen über einen MCP-Server und ruft Claude nur für das Verstehen der Dokumentation auf. Er schreibt nie in die Abrechnung, sondern in eine Review-Queue.

```mermaid
flowchart TB
    QS["Quellsysteme (ab MVP)<br/>KIS, Leistungserfassung"] --> PS["Pseudonymisierung"]
    SAP["SAP-Mock als MCP-Server<br/>Demo, synthetische Daten"] -. "Demo statt Quellsystem" .-> FS
    PS --> FS[("Fall-Store")]
    TD["Tarifdaten<br/>TARDOC 1.4c_260402"] --> MCP["Tarif-MCP-Server<br/>Katalog, Regel-Engine"]
    FS --> AG["Agent-Service<br/>Workflow Fallprüfung + Agent-Schleife"]
    MCP -- MCP --> AG
    AG <--> API["Claude API<br/>Tool-Use, Prompt-Caching"]
    AG --> EV["Eval und Monitoring"]
    AG --> RV["Review-Oberfläche<br/>Codierung entscheidet"]
    AG --> AU[("Audit-Log")]
    RV --> AU
```

Warum diese Schnitte: Weil der Tarif-MCP-Server getrennt ist, kann er jährlich ausgetauscht und auch von Claude Code oder anderen Clients genutzt werden. Die Pseudonymisierung vor dem Fall-Store sorgt dafür, dass keine Personendaten zum Modell gelangen. Das Eval-Modul läuft bei jedem Wechsel von Prompt, Modell oder Katalog.

| Baustein | Demo | MVP |
| --- | --- | --- |
| Fall-Store | JSON-Dateien | Datenbank im Spitalnetz, z. B. PostgreSQL |
| Tarif-MCP-Server | Python, TARDOC 1.4c per Import-Skript | Offizielle Tarifdaten, versioniert |
| Agent-Service | Python mit Anthropic SDK, CLI | Claude Agent SDK, API-Dienst |
| Review-Oberfläche | Einfache Web-App (Streamlit) und Eval-Bericht | Web-App mit Bestätigen und Verwerfen |
| Anbindung Quellsysteme | SAP-Mock als MCP-Server mit synthetischen Daten | Schnittstelle zu KIS bzw. SAP (HL7/FHIR oder Export) |

**Stand der Demo (7. Dezember 2026).** Gebaut sind: Fall-Store als Dateien, der SAP-Mock als MCP-Server (INT-05), die Regel-Engine und der Katalog-Import, die Fallprüfung als fester Workflow (Betriebsart A) mit Claude für die Dokumentation, Review-Queue, Review-App und Audit-Log (INT-04) sowie die Evals (INT-03). Nicht gebaut sind: ein eigener Tarif-MCP-Server (die Demo liest den importierten Katalog direkt als Bibliothek), die Pseudonymisierung (die Demo hat keine Personendaten) und der Agent mit Werkzeugschleife (Betriebsart B). Das README zeigt das Diagramm des gebauten Stands.

## Aufbau des Agenten

Der Agent besteht aus zwei Betriebsarten. Die Fallprüfung ist ein fester **Workflow**: Die Schritte sind immer gleich, und Claude liest nur die Dokumentation. Offene Aufgaben wie Rückfragen, Tarif-Fragen und Folgenanalysen übernimmt ein **Agent mit Tool-Schleife**: Claude entscheidet dort selbst, welche Werkzeuge es in welcher Reihenfolge braucht. So bleibt der häufigste Fall billig, schnell und reproduzierbar, und die Flexibilität gibt es nur dort, wo sie nötig ist.

### Betriebsart A: Workflow «Fallprüfung» (Demo)

1. Fall laden und pseudonymisieren (ab MVP).
2. Regel-Engine prüft die erfassten Codes deterministisch.
3. Claude liest die Dokumentation und meldet MISSING, UNSUPPORTED und QUANTITY als strukturierte Ausgabe mit JSON-Schema (Entscheid D-17).
4. Guardrails im Code: Codes ausserhalb des Katalogs und Zitate, die nicht wörtlich in der Dokumentation stehen, werden verworfen.
5. Die Befunde aus Regeln und Claude werden zusammengeführt, protokolliert und der Codierung zur Prüfung vorgelegt.

### Betriebsart B: Agent mit Werkzeugen (MVP und Produkt)

Claude arbeitet in einer Schleife: planen, Werkzeug aufrufen, Ergebnis lesen, weiter oder abschliessen. Umsetzbar mit dem Claude Agent SDK. Die Werkzeuge werden als MCP-Server bereitgestellt, damit sie auch in Claude Code oder anderen Clients nutzbar sind.

| Werkzeug | Zweck | Art | Darf verändern? |
| --- | --- | --- | --- |
| `get_case` | Fall mit Dokumentation und erfassten Leistungen laden | Lesen, Fall-Store | Nein |
| `lookup_tariff` | Katalogpositionen nach Code oder Stichwort suchen, versioniert | Lesen, Tarif-MCP | Nein |
| `run_rule_check` | Regel-Engine auf einen Fall oder eine Code-Liste anwenden | Rechnen, Tarif-MCP | Nein |
| `search_tariff_docs` | In Tarifdokumentation und FAQ suchen, mit Quellenangabe | Lesen, Retrieval | Nein |
| `compare_tariff_versions` | Unterschiede zwischen zwei Katalogversionen | Rechnen, Tarif-MCP | Nein |
| `query_cases` | Fälle nach Codes, Zeitraum oder Klinik filtern (aggregiert) | Lesen, Fall-Store | Nein |
| `report_findings` | Befunde strukturiert abgeben | Ausgabe | Nein |
| `draft_physician_query` | Rückfrage an die Ärztin entwerfen | Entwurf | Nein, nur Entwurf |
| `submit_for_review` | Befund oder Entwurf in die Review-Queue stellen | Schreiben, Review-Store | Ja, nur in die Queue |

### Guardrails und Mensch im Loop

- **Kein Schreibzugriff auf die Abrechnung.** Der Agent kann nur in die Review-Queue schreiben. Korrekturen macht die Codierung.
- **Belegpflicht:** Jeder Befund braucht ein Zitat oder eine Regel-ID. Ohne Beleg wird er verworfen.
- **Katalogbindung:** Nur Codes der aktiven Katalogversion sind erlaubt.
- **Datenminimierung:** Der Agent sieht Freitext und Codes, aber keine Namen und Nummern von Patienten. Dafür sorgt die Pseudonymisierung vor dem Modellaufruf.
- **Budget und Abbruch:** Die Zahl der Schleifendurchläufe und Tokens pro Aufgabe ist begrenzt. Bei Unsicherheit eskaliert der Agent an einen Menschen, statt zu raten.
- **Audit-Log:** Prompt-Version, Modell, Werkzeugaufrufe, Befunde und der menschliche Entscheid werden gespeichert.

### Evaluation des Agenten

- **Workflow:** Gold-Set auf Ebene Befund (Typ und Code), Precision und Recall pro Typ, Zitatgenauigkeit.
- **Agent:** Aufgaben-Evals mit erwartetem Ergebnis, z. B. «Welche Fälle sind von der Änderung bei Code X betroffen?». Gemessen werden die Korrektheit, die Zahl der Werkzeugaufrufe und die Kosten. Dazu kommen Stichproben mit Bewertung durch Fachpersonen.
- **Regression:** Jeder Prompt-, Modell- oder Katalogwechsel löst den vollständigen Eval-Lauf in der CI aus.

## Use Cases des Agenten

Für die Bewerbung reichen UC-1 und UC-2 mit einem sauberen Evaluations-Set. UC-3 bis UC-5 zeigen im Gespräch, wohin das Produkt geht. UC-6 bis UC-8 sind die eigentlichen Geschäftstreiber für ein Spital.

| ID | Use Case | Auslöser | Ergebnis | Betriebsart | Stufe |
| --- | --- | --- | --- | --- | --- |
| UC-1 | Leistungsabgleich Einzelfall | Fall wird abgeschlossen | Befunde MISSING, UNSUPPORTED, QUANTITY mit Zitat | Workflow | Demo |
| UC-2 | Regelprüfung vor Fakturierung | Fall wird abgeschlossen | Verstösse gegen Höchstmengen, Abhängigkeiten, Ausschlüsse und Pauschalenregel | Regel-Engine, kein LLM | Demo |
| UC-3 | Pauschale oder Einzelleistung? | Fall mit pauschalenrelevanter Leistung | Hinweis, ob eine ambulante Pauschale greift, mit Begründung | Workflow | MVP |
| UC-4 | Rückfrage an die Ärztin | Dokumentation unklar oder lückenhaft | Kurzer Entwurf einer Rückfrage zur Freigabe durch die Codierung | Agent | MVP |
| UC-5 | Tarif-Assistent für die Codierung | Frage im Chat | Antwort mit Quelle aus Katalog und Dokumentation | Agent | MVP |
| UC-6 | Tagesbatch mit Priorisierung | Nächtlicher Lauf | Liste der Fälle nach Ertragswirkung sortiert | Workflow | MVP |
| UC-7 | Folgenanalyse Tarif-Update | Neue Katalogversion (jährlich) | Betroffene Codes, Regeln und Fälle, Schulungsbedarf | Agent | Produkt |
| UC-8 | Muster- und Rückweisungsanalyse | Monatlich oder bei Rückweisungen durch Versicherer | Häufige Fehler pro Klinik, Ursachen, Massnahmenvorschläge | Agent | Produkt |

Bewusst nicht übernommen: medizinische Indikationsprüfung, automatische Korrektur der Rechnung und die direkte Kommunikation mit Versicherern.
