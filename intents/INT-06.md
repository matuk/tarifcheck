# INT-06 Demo-Story und README

| Feld | Wert |
| --- | --- |
| Status | Umgesetzt am 2026-12-07, PR https://github.com/matuk/tarifcheck/pull/8 |
| Reihenfolge | 6 |
| Anforderungen | – |
| Voraussetzung | alle |
| Unterlagen | `docs/decisions.md` (D-02, D-07, D-40 bis D-42) |

> *Als Interviewer bei Anthropic will ich in drei Minuten verstehen, welches Problem das Projekt löst, wie es gebaut ist und wie gut es funktioniert.*

- **Abnahme:** Das README ist auf Englisch und hat einen kurzen Problemabschnitt zu TARDOC, das Architekturdiagramm, den Schnellstart, die Eval-Tabelle mit Baseline und Claude sowie Screenshots der Review-App. Dazu kommt ein Abschnitt «Design decisions» und einer «What production would need». Dort steht, dass die Regelprüfung produktiv über den offiziellen TarifMatcher der OAAT laufen würde und die Annahmen A-01 und A-02 offenliegen. Alle Fallbeispiele bleiben auf Deutsch.
- **Nicht-Ziel:** Keine Marketingversprechen. Es gelten nur gemessene Zahlen.

## Ergebnis

- **README** (Englisch, eine Datei, Entscheid D-41): Problem, Funktionsweise am Fall INT03-11 (Falltext deutsch), Architekturdiagramm des gebauten Stands, Resultate mit Baseline und Claude, drei Screenshots der Review-App, «Design decisions», «What production would need» (TarifMatcher der OAAT, Annahmen A-01 und A-02), Schnellstart, darunter die Referenz.
- **Nur gemessene Zahlen:** Jede Zahl stammt aus einer Datei in `evals/results/`. Das knapp verfehlte Ziel bei `QUANTITY` (Recall 0,88 auf dem Test-Split) steht mit Ursache im Text, ebenso die Grösse des Sets und die Herkunft der Fälle.
- **Antwortzeit** (Entscheid D-40), Dev-Split, 24 Fälle: `claude-sonnet-5-5` Median 1,8 s, Maximum 3,3 s; `claude-haiku-5-5` Median 2,2 s, Maximum 3,5 s. Ziel NFR-04: unter 15 s.
- **Dev-Split neu gemessen:** Sonnet 1,00 / 1,00. Haiku 0,95 / 1,00 (ein falscher Befund `QUANTITY`), im Lauf von INT-03 waren es 1,00 / 1,00 bei gleichem Prompt. Die Resultate schwanken also zwischen Läufen.
- **Screenshots:** vom Projektinhaber aufgenommen, `docs/img/`.

### Offene Punkte

- Das Repository ist privat. Für die Bewerbung braucht es Zugriff für die Prüfenden oder ein öffentliches Repository; das berührt die ungeklärten Nutzungsbedingungen der OAAT (Entscheide D-05, D-34).
- Kosten in Franken oder Dollar pro Fall stehen nicht im README, nur gemessene Token.
- Die Schwankung zwischen Läufen ist nicht systematisch gemessen (mehrere Läufe pro System wären nötig).
- `intents/INT-00.md` nennt noch «Pull Request ausstehend».
