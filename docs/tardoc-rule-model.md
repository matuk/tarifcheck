# TARDOC-Regelmodell

Analyse von `Anhang_A2_Katalog_des_TARDOC_1.4c.xlsx` (technische Version 1.4c_260402) vom 5. Dezember 2026.

Die Datei enthält TARDOC in der technischen Version **1.4c_260402** mit 1'388 Tarifpositionen. Die Positionstypen sind H (Hauptleistung, 1'042), Z (Zuschlag, 254), R (Wechselzeit, 86) und B (prozentualer Zuschlag, 6). Die Regeln stehen als halbstrukturierter Text in der Spalte «Regeln bezogen auf die Tarifmechanik». 99,6 % der 10'703 Regelzeilen lassen sich acht Mustern zuordnen, also deterministisch parsen.

| Regeltyp | Zeilen | Beispiel aus dem Katalog | In der Demo? |
| --- | --- | --- | --- |
| Nicht kumulierbar mit | 4'258 | Nicht kumulierbar mit AA.00.0030 | Ja |
| Kumulierbar mit | 4'188 | Kumulierbar mit AR.00.0020 Wechselzeit … | Ja, nach Annahme A-01 (siehe `open_questions.md`) |
| Mengenbegrenzung | 1'301 | ≤ 1 Mal pro Sitzung, ≤ 1 Mal pro Seite | Pro Sitzung, Seite, Hauptleistung: ja. Pro Tag oder N Tage: nein |
| Zuschlag zu | 519 | Zuschlag zu AA.00.0010 | Ja |
| Seitenangabe Pflicht | 167 | Bei dieser Leistung muss die Seite angegeben werden | Ja |
| Nur kumulierbar mit | 120 | Nur kumulierbar mit AK.00.0010 | Ja |
| Geschlecht / Alter | 111 | weiblich; ≤ 16 Jahre | Ja, Fälle erhalten Alter und Geschlecht |
| Sonstige | 39 | ≤ 4 Sitzungen pro 360 Tage | Nein |

Viele Regeln gelten für ganze Kapitel oder Leistungsgruppen («Für alle Tarifpositionen des Kapitels EA gilt: …»). Der Import muss sie auf die einzelnen Positionen auflösen. Dafür gibt es die Blätter Kapitel und Leistungsgruppen.

**Semantik laut Katalog (Generelle Interpretation 15 und 17):** Kumulationsregeln und Mengenbegrenzungen gelten grundsätzlich pro Sitzung. Hauptleistungen sind miteinander kumulierbar, sofern keine Einschränkung besteht. Zuschläge erben die Kumulationsregeln ihrer Hauptleistung. Begrenzungen pro Zeiteinheit gelten pro Leistungserbringer und rollierend. Wenn «pro Seite» in der Bezeichnung steht, muss die Seite dokumentiert sein. Diese Regeln gehören als Quelle in den Code (GI-15, GI-17).

**Weitere nützliche Spalten:** «Vorgängerposition» (TARMED-Code, sehr wertvoll für Use Case UC-7 Tarifwechsel), «Qualitative Dignität» (welche Facharztqualifikation die Leistung erbringen darf), «Pflichtleistung» (KVG-Deckung), AL und IPL (normierte Taxpunkte), «Zeit LieS» und «Sparte».

**Bewusst nicht in der Demo:** Begrenzungen pro Zeitraum (dazu bräuchte es die Fallhistorie), Dignitätsprüfung (dazu bräuchte es Daten zum Leistungserbringer), Wechselzeiten-Logik und prozentuale Zuschläge (Typ B).

## Hinweis für die Testfälle

Die Folgeposition der Konsultation (AA.00.0020) zählt pro 1 Minute und ist auf höchstens 15-mal pro Sitzung begrenzt, nicht pro 5 Minuten. Die synthetischen Fälle müssen das abbilden.

Offene Auslegungsfragen und Annahmen: `docs/open_questions.md`.
