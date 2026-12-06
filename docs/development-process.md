# Entwicklungsprozess: Intent-Based Development

Die Absicht ist das führende Artefakt, nicht der Code. Jede Funktion entsteht aus einer kurzen Intent-Beschreibung mit messbaren Abnahmekriterien. Daraus folgen zuerst die Evaluationsfälle und erst danach die Implementierung. Code, den Claude Code schreibt, gilt als fertig, wenn die Evals grün sind und ein Mensch den Diff geprüft hat, nicht wenn er «laufbar aussieht».

Ich verstehe Intent-Based Development hier als Variante der spezifikationsgetriebenen Entwicklung mit KI-Agenten. Es gibt keinen festen Standard, darum ist das Vorgehen unten mein Vorschlag.

| Phase | Leitfrage | Artefakt im Repo | Gate (wer gibt frei) |
| --- | --- | --- | --- |
| 1. Intent | Welches Problem lösen wir für wen, und woran erkennen wir Erfolg? | `intents/INT-xx.md`: Absicht, Nutzer, Abnahmekriterien, Nicht-Ziele | Du als Product Owner |
| 2. Spezifikation | Was genau muss das System tun, und was nicht? | `docs/PRD.md` mit Anforderungs-IDs, die auf die Intents verweisen | Du, optional eine Codierfachperson |
| 3. Evals zuerst | Welche Fälle beweisen, dass es funktioniert? | `evals/cases/`, `evals/gold_INT-xx.json` und eine Zielmetrik pro Intent | Fachliche Prüfung der Gold-Labels |
| 4. Architektur | Was ist Regel, was ist Modell, was ist Werkzeug? | `docs/architecture.md`, Entscheidungsprotokolle (ADR) | Review durch dich |
| 5. Umsetzung | Kleinster Schritt, der eine Eval grün macht? | Code von Claude Code, `CLAUDE.md` mit Projektregeln, ein Pull Request pro Intent | Eval-Lauf in der CI und dein Code-Review |
| 6. Messen und lernen | Wo liegt das Modell daneben, und warum? | `evals/results/` pro Modellversion, Fehleranalyse | Entscheid: Intent erfüllt, anpassen oder verwerfen |

**Regeln für die Zusammenarbeit mit Claude Code**

- `CLAUDE.md` enthält Architekturprinzipien, Namenskonventionen, verbotene Muster (z. B. keine echten Patientendaten, keine erfundenen Tarifcodes) und die Testbefehle.
- Pro Sitzung gibt es genau einen Intent. Zuerst lässt du einen Plan erstellen und prüfst ihn, erst dann wird umgesetzt.
- Jeder Befundtyp und jede Regel hat mindestens einen positiven und einen negativen Eval-Fall.
- Prompt-Änderungen werden wie Code behandelt: versioniert, mit Eval-Lauf vorher und nachher.

**Beispiel-Intent INT-01**

> *Als Codierfachperson will ich für einen ambulanten Fall sehen, welche dokumentierten Leistungen nicht erfasst sind, mit wörtlichem Beleg aus der Dokumentation, damit ich fehlende Erträge in unter einer Minute prüfen kann.*
>
> Abnahme: Recall ≥ 0,9 und Precision ≥ 0,85 für MISSING im Eval-Set. Jeder Befund hat ein Zitat, das wörtlich in der Dokumentation vorkommt. Es gibt keine Codes ausserhalb des Katalogs. Nicht-Ziel: automatische Korrektur der Abrechnung.

Quelle: Design-Dokument «tarifcheck – Entwicklungsprozess, PRD und Agenten-Architektur», Stand 5. Dezember 2026.
