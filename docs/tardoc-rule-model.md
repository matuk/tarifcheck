# TARDOC-Regelmodell

Analyse von `Anhang_A2_Katalog_des_TARDOC_1.4c.xlsx` (technische Version 1.4c_260402) vom 5. Dezember 2026.

Die Datei enthält TARDOC in der technischen Version **1.4c_260402** mit 1'388 Tarifpositionen. Die Positionstypen sind H (Hauptleistung, 1'042), Z (Zuschlag, 254), R (Referenzleistung nach GI-06, 86: Wechselzeiten, aber auch Befundungen wie GG.30.0020) und B (prozentualer Zuschlag, 6). Die Regeln stehen als halbstrukturierter Text in der Spalte «Regeln bezogen auf die Tarifmechanik». Alle 10'703 Regelzeilen lassen sich acht Mustern zuordnen, also deterministisch parsen (Stand Import INT-00, Zahlen aus `import_report.json`).

| Regeltyp | Zeilen | Beispiel aus dem Katalog | In der Demo? |
| --- | --- | --- | --- |
| Nicht kumulierbar mit | 4'258 | Nicht kumulierbar mit AA.00.0030 | Ja |
| Kumulierbar mit | 4'188 | Kumulierbar mit AR.00.0020 Wechselzeit … | Ja, nach Annahme A-01 (siehe `open_questions.md`): als Erlaubnis, und bei Referenzleistungen als Pflicht, eine der genannten Positionen zu erfassen |
| Mengenbegrenzung | 1'315 | ≤ 1 Mal pro Sitzung, ≤ 1 Mal pro Seite, ≤ 4 Sitzungen pro 360 Tage | Pro Sitzung, Seite, Hauptleistung: ja (1'093 Zeilen). Pro Tag, N Tage, Probe, Patient und weitere Einheiten: nein (222 Zeilen) |
| Zuschlag zu | 519 | Zuschlag zu AA.00.0010 | Ja |
| Seitenangabe Pflicht | 167 | Bei dieser Leistung muss die Seite angegeben werden | Ja |
| Nur kumulierbar mit | 120 | Nur kumulierbar mit AK.00.0010 | Ja |
| Geschlecht / Alter | 136 | weiblich; ≤ 16 Jahre (+30 Tage) | Ja, Fälle erhalten Alter und Geschlecht |
| Sonstige | 0 | – | Nein. Zeilen ohne bekanntes Muster bleiben im Katalog als `other` erhalten und werden nie angewendet |

Viele Regeln gelten für ganze Kapitel oder Leistungsgruppen («Für alle Tarifpositionen des Kapitels EA gilt: …»). Der Import muss sie auf die einzelnen Positionen auflösen. Dafür gibt es die Blätter Kapitel und Leistungsgruppen.

**Befunde aus dem Import (INT-00):**

- Die Datei wiederholt Kapitel- und Leistungsgruppenregeln bereits bei jeder betroffenen Position (5'762 der 10'703 Zeilen, 177 verschiedene Regeln). Der Import liest die Herkunft aus dem Vorsatz und prüft, ob jede Regel bei allen Mitgliedern steht: 175 von 177, die zwei Ausnahmen sind Annahme A-05.
- Das Ziel einer Regel ist nicht immer eine Position: 3'014 Zeilen verweisen auf ein Kapitel (z. B. «Kumulierbar mit CA.00 Hausärztliche Grundleistungen»), 99 auf eine Leistungsgruppe. Der Katalog löst diese Verweise beim Laden auf Positionen auf. Kein Verweis läuft ins Leere.
- 53 Zeilen nennen mehrere Ziele in einem Satz (Annahme A-03). Bei drei Zuschlägen weicht die Spalte «Parent» von den Zeilen «Zuschlag zu» ab (Annahme A-04).
- 10'481 der 10'703 Regelzeilen gehören zu einem Regeltyp, der in der Demo umgesetzt wird.
- Die Spalte «Vorgängerposition» enthält einzelne TARMED-Codes als Zahl (aus 00.0060 wurde 0.006). Der Import stellt das feste Format NN.NNNN wieder her.

**Semantik laut Katalog (Generelle Interpretation 15 und 17):** Kumulationsregeln und Mengenbegrenzungen gelten grundsätzlich pro Sitzung. Hauptleistungen sind miteinander kumulierbar, sofern keine Einschränkung besteht. Zuschläge erben die Kumulationsregeln ihrer Hauptleistung. Begrenzungen pro Zeiteinheit gelten pro Leistungserbringer und rollierend. Wenn «pro Seite» in der Bezeichnung steht, muss die Seite dokumentiert sein. Diese Regeln gehören als Quelle in den Code (GI-15, GI-17).

**Weitere nützliche Spalten:** «Vorgängerposition» (TARMED-Code, sehr wertvoll für Use Case UC-7 Tarifwechsel), «Qualitative Dignität» (welche Facharztqualifikation die Leistung erbringen darf), «Pflichtleistung» (KVG-Deckung), AL und IPL (normierte Taxpunkte), «Zeit LieS» und «Sparte».

**Bewusst nicht in der Demo:** Begrenzungen pro Zeitraum (dazu bräuchte es die Fallhistorie), Dignitätsprüfung (dazu bräuchte es Daten zum Leistungserbringer), Wechselzeiten-Logik und prozentuale Zuschläge (Typ B).

## Hinweis für die Testfälle

Die Folgeposition der Konsultation (AA.00.0020) zählt pro 1 Minute und ist auf höchstens 15-mal pro Sitzung begrenzt, nicht pro 5 Minuten. Die synthetischen Fälle müssen das abbilden.

## Umsetzung in der Regelprüfung (INT-02)

Ein Fall ist eine Sitzung (Entscheid D-12). Die Mengen werden pro Code summiert. Positionen vom Typ B und Regelzeilen ausserhalb der Demo werden nie angewendet.

| Befundtyp | Auslöser | Quelle am Befund | Annahme |
| --- | --- | --- | --- |
| `UNKNOWN_CODE` | Code steht weder im TARDOC-Katalog noch im Katalog der ambulanten Pauschalen | Katalogversion | – |
| `NOT_CUMULABLE` | Zwei erfasste Codes, einer nennt den anderen in «Nicht kumulierbar mit», und keine Erlaubnis einer tieferen Hierarchiestufe hebt das Verbot auf | Regelzeile, GI-15, GI-16 | A-02 bei Gleichstand |
| `ONLY_CUMULABLE` | Position mit «Nur kumulierbar mit» steht neben einem nicht erlaubten Code | Regelzeile | A-01, A-03 |
| `REFERENCE_MISSING` | Referenzleistung mit eigener «Kumulierbar mit»-Liste, keine der genannten Positionen erfasst | Regelzeile, GI-06 | A-01 |
| `SUPPLEMENT_WITHOUT_MAIN` | Zuschlag ohne eine seiner Hauptleistungen | Regelzeile, GI-06 | – (A-04 als Einstellung) |
| `QUANTITY_SESSION` | Menge über «pro Sitzung» | Regelzeile, GI-15 | – |
| `QUANTITY_SIDE` | Menge pro dokumentierter Seite über «pro Seite» | Regelzeile, GI-17 | – |
| `QUANTITY_MAIN_SERVICE` | Menge des Zuschlags über Begrenzung mal Menge der erfassten Hauptleistungen | Regelzeile | – (A-06: nicht bei Typ R) |
| `SIDE_MISSING` | Seitenangabe verlangt (Regelzeile oder «pro Seite» in der Bezeichnung), aber nicht erfasst | Regelzeile, GI-17 | – |
| `SEX`, `AGE` | Geschlecht oder Alter der Patientin, des Patienten passt nicht | Regelzeile | A-07 bei `AGE` |
| `FLAT_RATE_MIX` | Pauschale und TARDOC-Einzelleistungen in derselben Behandlung | Anhang B, Ziff. 6.1 Abs. 1 | – |

Rangfolge bei Verbot gegen Erlaubnis (GI-16): Kapitel, Unterkapitel, dann Position und Leistungsgruppe. Die tiefere Stufe gilt. Bei Gleichstand gilt das Verbot (A-02).

Offene Auslegungsfragen und Annahmen: `docs/open_questions.md`.
