# Intents für die Demo

Die Demo besteht aus sieben Intents in fester Reihenfolge. Jeder Intent ist ein Pull Request und hat eigene Evals. Die Regeln kommen zuerst, weil sie deterministisch sind und das Fundament für alles Weitere bilden. Die Oberfläche kommt nach den Evals, weil sie nur zeigt, was darunter funktioniert; der SAP-Mock tauscht danach nur die Fallquelle (Entscheid D-29).

| Reihenfolge | Intent | Anforderungen |
| --- | --- | --- |
| 0 | INT-00 TARDOC-Katalog importieren | FR-12 (neu) |
| 1 | INT-02 Regelprüfung | FR-02 |
| 2 | INT-01 Leistungsabgleich mit Claude | FR-01, FR-03, FR-04 |
| 3 | INT-03 Evaluations-Set und Bericht | FR-05 |
| 4 | INT-04 Review-Web-App | FR-06 (in die Demo vorgezogen) |
| 5 | INT-05 SAP-Mock als MCP-Server | FR-11 (neu) |
| 6 | INT-06 Demo-Story und README | – |

Arbeitsweise: ein Intent pro Claude-Code-Sitzung, zuerst Plan, dann Umsetzung. Details in `docs/development-process.md` und `CLAUDE.md`.

Wenn ein Intent abgeschlossen ist, wird sein Status in der Datei auf «Erledigt» gesetzt, mit Datum und Link zum Pull Request.
