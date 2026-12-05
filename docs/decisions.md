# Entscheide

| ID | Datum | Entscheid | Begründung |
| --- | --- | --- | --- |
| D-01 | 2026-12-05 | Die Demo erhält eine einfache Review-Web-App (INT-04), Vorschlag Streamlit. | Reviewer sollen den Ablauf sehen, nicht nur einen Bericht lesen. |
| D-02 | 2026-12-05 | README auf Englisch, Fallbeispiele, `docs/` und `intents/` auf Deutsch. | Publikum der Bewerbung ist international, die Fachdomäne ist schweizerisch. |
| D-03 | 2026-12-05 | SAP-Bezug über einen Mock als MCP-Server mit synthetischen Daten (INT-05). | Kein Zugang zu einem echten SAP-System. Klar als Mock gekennzeichnet, nur Lesezugriff. |
| D-04 | 2026-12-05 | Echter TARDOC-Katalog 1.4c (Anhang A2, OAAT) statt eines fiktiven Katalogs (INT-00). Die Fälle bleiben synthetisch. | Der Katalog ist öffentlich publiziert und macht die Demo fachlich glaubwürdig. |
| D-05 | 2026-12-05 | Originaldatei und erzeugter Gesamtkatalog kommen nicht ins Repository. Das Import-Skript lädt die Datei und prüft die Prüfsumme. | Nutzungsbedingungen der OAAT sind noch nicht geklärt. |
| D-06 | 2026-12-05 | Wir bleiben bei TARDOC 1.4c_260402, SHA-256 `df4961dd22e6983f0829dbc556092afdb8f86f129ff17e39ae0ca6bce95af256`. Ein späteres technisches Update wird ein eigener Intent. | Stabile Basis für Eval-Set und Gold-Labels. |
| D-07 | 2026-12-05 | Die Demo zeigt eine eigene Teilmenge der Regeln. Produktiv würde man den offiziellen TarifMatcher der OAAT anbinden und Claude nur für die Dokumentationsprüfung einsetzen. Das steht im README. | Ehrliche Abgrenzung, kein Nachbau eines offiziellen Werkzeugs. |
