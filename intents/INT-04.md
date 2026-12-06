# INT-04 Review-Web-App

| Feld | Wert |
| --- | --- |
| Status | Umgesetzt am 2026-12-06, PR https://github.com/matuk/tarifcheck/pull/6 |
| Reihenfolge | 4 |
| Anforderungen | FR-06 |
| Voraussetzung | INT-01 bis INT-03 (INT-05 folgt danach, Entscheid D-29) |
| Unterlagen | `docs/decisions.md` (D-01, D-29 bis D-34) |

> *Als Codierfachperson will ich Fall und Befunde auf einer Seite sehen und jeden Befund bestätigen oder verwerfen, damit die Prüfung schneller geht als heute.*

- **Abnahme:** Eine Fallliste zeigt die Zahl der Befunde pro Fall. Die Fallansicht zeigt die Dokumentation mit hervorgehobenem Zitat, die erfassten Leistungen und die Befunde, getrennt nach Regel und Claude. Jeder Befund lässt sich bestätigen, verwerfen oder kommentieren, und der Entscheid wird im Audit-Log gespeichert. Die App startet lokal mit einem Befehl. Die Oberfläche ist auf Deutsch.
- **Technik:** Vorschlag Streamlit, weil es rein in Python läuft und schnell gebaut ist. Die Alternative wäre FastAPI mit einer kleinen Weboberfläche, wenn die App später produktiv werden soll.
- **Nicht-Ziele:** Kein Login, keine Mehrbenutzerfähigkeit, kein Hosting.

## Ergebnis

- **Start:** `streamlit run app/review.py` (nach `pip install -e ".[app]"`). Ohne lokale Queue zeigt die App die Beispiel-Queue aus dem Repository (Entscheid D-34), mit Befunden aus Regeln und Claude. `python -m tarifcheck queue --with-claude` ergänzt die Dokumentationsprüfung.
- **Fallliste:** pro Fall die Zahl der Befunde aus Regeln und aus Claude, offene und entschiedene Befunde, Filter auf offene. Ein Klick auf die Fallnummer öffnet den Fall. Ohne Dokumentationsprüfung steht «nicht geprüft» statt 0.
- **Fallansicht:** links die Dokumentation mit markierten Zitaten (nummeriert wie die Befunde) und die erfassten Leistungen mit Bezeichnung, rechts die Befunde getrennt nach «Regelprüfung» und «Dokumentationsprüfung (Claude)», mit Bezeichnung des Codes, Beleg, Quelle, Annahmen, Katalogversion, Modell und Prompt-Version.
- **Entscheid:** Bestätigen, Verwerfen oder nur kommentieren. Jeder Entscheid ist eine Zeile in `audit/audit.jsonl` (Entscheide D-31, D-32).
- **Tests:** `tests/test_review.py` (Queue, Audit-Log, Markierung), `tests/test_cli.py` (Befehl `queue`), `tests/test_app.py` (Smoke-Test der App mit Klick auf einen Entscheid).
- **Evals:** unverändert, INT-04 ändert weder Regeln noch Prompt.

### Offene Punkte

- Die CI installiert Streamlit nicht; der Smoke-Test der App läuft nur lokal (Entscheid D-33).
- Die Beispiel-Queue wird nicht automatisch erneuert; nach Änderungen an Fällen oder Prompt braucht es einen neuen Lauf mit API-Schlüssel (Entscheid D-34). Ihre 12 Befunde von Claude zu den Regelfällen (INT02) sind nicht gegen Gold-Labels geprüft.
- Die Markierung zeigt die Zitate der Dokumentationsbefunde; Regelbefunde haben kein Zitat.
