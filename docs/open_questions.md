# Offene Fragen

Bis eine Frage geklärt ist, gilt die genannte Annahme. Jede Annahme ist im Code als Einstellung umgesetzt und an jedem Befund markiert, der von ihr abhängt. Ansprechperson: eine Codierfachperson (noch zu finden).

## Offen

1. **«Kumulierbar mit», Annahme A-01:** Bei Typ R und Z und bei Positionen mit «Nur kumulierbar» gilt die Liste als abschliessend, sonst nur als Information. Die Annahme ist im Code als Einstellung umgesetzt. Der Eval-Bericht weist aus, welche Befunde davon abhängen.
2. **Rangfolge, Annahme A-02:** Widersprechen sich eine Positionsregel und eine Kapitel- oder Leistungsgruppenregel, gilt die spezifischere Regel, also die Positionsregel. Befunde, die auf diesem Konflikt beruhen, werden in der Review-App als «Annahme» markiert.

3. **Zusammengesetzte Ziele, Annahme A-03:** 53 Regelzeilen nennen mehrere Ziele in einem Satz, z. B. «Nur kumulierbar mit LG-054 Positionen, kumulierbar mit hausärztlichen Leistungen im Rahmen von Palliative Care aus den Kapiteln [CA.15]». Annahme: Die Ziele gelten als Vereinigung (Leistungsgruppe plus genannte Kapitel bzw. Positionen). Eine Form ist damit nicht geklärt: «Kumulierbar mit LG-501 Positionen, die mit der Fachärztlichen Unterstützung [WF.00] kumulierbar sind» (1 Zeile, Position WF.00.0010). Der Import entscheidet nichts: Er hält alle genannten Ziele fest und markiert die Regel mit `needs_interpretation`. Die vollständige Liste steht im Import-Bericht (`import_report.json`, Feld `needs_interpretation`).
4. **«Parent» und «Zuschlag zu», Annahme A-04:** Bei drei Zuschlägen (MK.20.0300, MK.20.0310, VG.10.0110) nennt die Spalte «Parent» mehr Hauptleistungen als die Regelzeilen «Zuschlag zu». Annahme: Die Spalte «Parent» ist die vollständige Liste, eine Hauptleistung aus einer der beiden Quellen genügt. Der Katalog enthält beide Angaben getrennt (`parents` und Regeln vom Typ `supplement_to`), der Import-Bericht führt die Abweichungen im Feld `parent_mismatches`.
5. **Kapitel als Mitglied einer Leistungsgruppe, Annahme A-05:** LG-201 und LG-202 führen neben einzelnen Positionen ganze Kapitel als Mitglieder (GG.10, GG.15, GM bzw. GM, GP). Die Gruppenregel («Für alle Tarifpositionen der Leistungsgruppe LG-201 gilt: Kumulierbar mit GA.00.0010 …») steht im Katalog aber nur bei den einzeln genannten Positionen (4 von 87 bzw. 3 von 69). Annahme: Als Ziel einer Regel umfasst die Leistungsgruppe alle Positionen der genannten Kapitel. Die Gruppenregel selbst gilt nur dort, wo der Katalog sie ausweist; der Import ergänzt keine Regeln. Der Import-Bericht führt die beiden Fälle im Feld `scoped_rules_incomplete`.

Für A-03 bis A-05 gilt: Die Einstellung im Code und die Markierung am Befund folgen mit der Regelprüfung (INT-02). INT-00 liefert nur die Daten dafür.

## Neue Fragen

Neue Auslegungsfragen werden hier mit fortlaufender Nummer ergänzt (A-06, A-07 …), nicht im Code gelöst.
