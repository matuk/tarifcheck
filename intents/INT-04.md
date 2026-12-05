# INT-04 Review-Web-App

| Feld | Wert |
| --- | --- |
| Status | Offen |
| Reihenfolge | 5 |
| Anforderungen | FR-06 |
| Voraussetzung | INT-01 bis INT-03, INT-05 |
| Unterlagen | `docs/decisions.md` (D-01) |

> *Als Codierfachperson will ich Fall und Befunde auf einer Seite sehen und jeden Befund bestätigen oder verwerfen, damit die Prüfung schneller geht als heute.*

- **Abnahme:** Eine Fallliste zeigt die Zahl der Befunde pro Fall. Die Fallansicht zeigt die Dokumentation mit hervorgehobenem Zitat, die erfassten Leistungen und die Befunde, getrennt nach Regel und Claude. Jeder Befund lässt sich bestätigen, verwerfen oder kommentieren, und der Entscheid wird im Audit-Log gespeichert. Die App startet lokal mit einem Befehl. Die Oberfläche ist auf Deutsch.
- **Technik:** Vorschlag Streamlit, weil es rein in Python läuft und schnell gebaut ist. Die Alternative wäre FastAPI mit einer kleinen Weboberfläche, wenn die App später produktiv werden soll.
- **Nicht-Ziele:** Kein Login, keine Mehrbenutzerfähigkeit, kein Hosting.
