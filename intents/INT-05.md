# INT-05 SAP-Mock als MCP-Server

| Feld | Wert |
| --- | --- |
| Status | Offen |
| Reihenfolge | 4 |
| Anforderungen | FR-11 |
| Voraussetzung | INT-01 |
| Unterlagen | `docs/decisions.md` (D-03) |

> *Als Spital-IT will ich sehen, dass tarifcheck die Leistungsdaten direkt aus dem Quellsystem lesen kann, ohne dass jemand Dateien exportiert, damit die Integration realistisch wirkt.*

- **Abnahme:** Ein MCP-Server simuliert eine Leistungsdaten-Schnittstelle im Stil einer SAP-OData-API (Fälle, Leistungspositionen, Katalogversion). Er hat nur Lesezugriff und die Werkzeuge `list_cases`, `get_case` und `get_service_items`. Der Agent-Service holt die Fälle über diesen Server statt aus einer Datei. Die Datenquelle lässt sich über eine Einstellung zwischen Datei und Mock wechseln. Derselbe Server funktioniert auch in Claude Code oder Claude Desktop.
- **Kennzeichnung:** Die Daten und das Schema sind überall klar als Mock mit synthetischen Daten gekennzeichnet. Es gibt keine SAP-Logos und keinen Hinweis auf eine offizielle SAP-Schnittstelle. Im README steht, wie man den Mock gegen ein echtes System austauscht, z. B. über SAP BTP und die Integration Suite.
- **Nicht-Ziele:** Kein Schreibzugriff, keine Authentifizierung gegen ein echtes System.
