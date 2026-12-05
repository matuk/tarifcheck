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
| D-08 | 2026-12-05 | `openpyxl` wird als Abhängigkeit aufgenommen, um die Excel-Datei der OAAT zu lesen (INT-00). | Ein eigener XLSX-Parser mit der Standardbibliothek wäre mehr Code, der getestet und gepflegt werden muss. |
| D-09 | 2026-12-05 | Der Testkatalog `tests/fixtures/mini_catalog.json` enthält nur synthetische Positionen im erfundenen Kapitel ZZ, das es im TARDOC nicht gibt. Er entsteht aus `tests/synthetic_workbook.py` und wird nie in Fällen, Evals oder Befunden verwendet. | Keine OAAT-Inhalte im Repository (D-05) und keine Verwechslung mit echten Tarifcodes. |
| D-10 | 2026-12-05 | `data/tariff/sources.toml` ist das maschinenlesbare Verzeichnis der Tarifquellen (Datei, URL, technische Version, SHA-256). `SOURCES.md` bleibt der lesbare Nachweis, ein Test prüft die Übereinstimmung. | Die Tarifversion ist ein Parameter. Im Code stehen weder Version noch URL noch Prüfsumme. |
| D-11 | 2026-12-05 | Der Katalog löst Kapitel- und Leistungsgruppenregeln so auf: Jede Position führt alle Regeln, die für sie gelten, mit Angabe der Herkunft (Position, Kapitel oder Leistungsgruppe). Ziele einer Regel bleiben Verweise und werden beim Laden über die Verzeichnisse `chapters` und `service_groups` auf Positionen aufgelöst. | Die OAAT-Datei wiederholt Kapitel- und Gruppenregeln bereits bei jeder Position. Verweise halten den Katalog klein und verlustfrei, die Herkunft wird für A-02 gebraucht. |
