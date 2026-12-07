# INT-05 SAP-Mock als MCP-Server

| Feld | Wert |
| --- | --- |
| Status | Umgesetzt am 2026-12-06 |
| Reihenfolge | 5 |
| Anforderungen | FR-11 |
| Voraussetzung | INT-01 |
| Unterlagen | `docs/decisions.md` (D-03, D-35 bis D-39) |

> *Als Spital-IT will ich sehen, dass tarifcheck die Leistungsdaten direkt aus dem Quellsystem lesen kann, ohne dass jemand Dateien exportiert, damit die Integration realistisch wirkt.*

- **Abnahme:** Ein MCP-Server simuliert eine Leistungsdaten-Schnittstelle im Stil einer SAP-OData-API (Fälle, Leistungspositionen, Katalogversion). Er hat nur Lesezugriff und die Werkzeuge `list_cases`, `get_case` und `get_service_items`. Der Agent-Service holt die Fälle über diesen Server statt aus einer Datei. Die Datenquelle lässt sich über eine Einstellung zwischen Datei und Mock wechseln. Derselbe Server funktioniert auch in Claude Code oder Claude Desktop.
- **Kennzeichnung:** Die Daten und das Schema sind überall klar als Mock mit synthetischen Daten gekennzeichnet. Es gibt keine SAP-Logos und keinen Hinweis auf eine offizielle SAP-Schnittstelle. Im README steht, wie man den Mock gegen ein echtes System austauscht, z. B. über SAP BTP und die Integration Suite.
- **Nicht-Ziele:** Kein Schreibzugriff, keine Authentifizierung gegen ein echtes System.

## Ergebnis

- **Server:** `python -m sap_mock_mcp` (stdio), Paket `src/sap_mock_mcp/`. Drei Werkzeuge, nur lesend: `list_cases` (mit `top`, `skip` und Gesamtzahl), `get_case` (Kopf, Geschlecht und Alter, Dokumentation, Tarifversion), `get_service_items` (erfasste Zeilen). Eine unbekannte Fall-ID ist ein Fehler, keine leere Antwort.
- **Kennzeichnung:** «SAP-style mock, synthetic data» im Server-Hinweis, in jeder Werkzeugbeschreibung und in jeder Antwort (Entscheid D-35).
- **Quelle umschalten:** `TARIFCHECK_SOURCE=sap_mock` für `check <Fall-ID>`, `queue` und die Review-App; Standard bleibt `file` (Entscheid D-37). Die App zeigt die Quelle in der Seitenleiste.
- **Gleichheit:** Alle 82 Fälle kommen über den Mock identisch zu den Dateien an (ohne Eval-Felder), und die Regelprüfung ergibt dieselben 31 Befunde (`tests/test_real_catalog.py`).
- **Tests:** `tests/test_sap_mock.py` (Server im Prozess), `tests/test_sources.py` (echter Weg über stdio), dazu Tests für CLI und App. Die CI installiert das Extra `mcp`.
- **Evals:** unverändert, INT-05 ändert weder Regeln noch Prompt.
- **Claude Code und Claude Desktop:** Einrichtung im README. In Claude Code am 2026-12-07 geprüft: Der Server wurde mit `claude mcp add` eingebunden, `list_cases` lieferte alle 82 Fälle mit Tarifversion, `get_service_items` die vier Zeilen von INT03-12. Claude Desktop wurde nicht geprüft.

### Offene Punkte

- `Subject` ist der Text aus `focus` der Falldatei und nennt bei vielen Fällen den erwarteten Befund («Dokumentiertes EKG ist nicht erfasst»). Die Dokumentationsprüfung von tarifcheck sendet dieses Feld nicht an Claude; ein anderer MCP-Client sieht es aber. Ein Quellsystem hätte kein solches Feld.
- Der Mock liefert keine eigenen Daten, sondern die Fälle des Repositories (Entscheid D-36).
- Die Dokumentation kommt in der Demo aus derselben Schnittstelle wie die Leistungen (Entscheid D-39).
- Jeder Lesevorgang startet einen Serverprozess (rund 0,5 Sekunden für einen Fall, 1,5 Sekunden für alle). Für die Demo genügt das; ein Dienst würde die Verbindung offen halten.
