# Eval report: mode `baseline`, catalogue 1.4c_260402

- Cases: 24 (20 with expected findings, 4 clean)
- Gold labels: `evals/gold_INT-*.json`
- Matching: (case, finding type, code)
- Precision 0.67, recall 0.36 (10 correct, 5 false positives, 18 missed)
- Result: PASSED (target: none, reference run)
- Split: `test` (`evals/splits.json`)
- System: `keyword-baseline v1`

| Finding type | Precision | Recall | Correct | False positives | Missed | Positive cases | Negative cases |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `MISSING` | 0.17 | 0.10 | 1 | 5 | 9 | 8 | 16 |
| `UNSUPPORTED` | 1.00 | 0.40 | 4 | 0 | 6 | 8 | 16 |
| `QUANTITY` | 1.00 | 0.62 | 5 | 0 | 3 | 8 | 16 |

## Findings dropped by the guardrails

| Reason | Findings |
| --- | --- |
| `quantity_not_different` | 21 |

## Cases without a usable answer

None.

## Findings that depend on an assumption

None.

## Recall per difficulty

| Difficulty | Cases | Expected | Correct | Recall | False positives |
| --- | --- | --- | --- | --- | --- |
| `clean` | 3 | 0 | 0 | n/a | 3 |
| `direct` | 1 | 2 | 1 | 0.50 | 0 |
| `exclusion` | 1 | 0 | 0 | n/a | 0 |
| `flat_rate` | 1 | 1 | 1 | 1.00 | 0 |
| `implied` | 1 | 1 | 0 | 0.00 | 0 |
| `long_text` | 3 | 4 | 2 | 0.50 | 4 |
| `mixed` | 2 | 1 | 1 | 1.00 | 0 |
| `negation` | 9 | 12 | 5 | 0.42 | 4 |
| `not_mentioned` | 3 | 5 | 4 | 0.80 | 0 |
| `quantity` | 10 | 13 | 5 | 0.38 | 2 |
| `side` | 1 | 1 | 0 | 0.00 | 0 |
| `synonym` | 4 | 8 | 2 | 0.25 | 1 |
| `typo` | 3 | 2 | 0 | 0.00 | 0 |

## Error analysis per case

- **INT01-08** (Zweite Röntgenaufnahme des Knies ist nicht erfasst)
  - missed: `MISSING` on `GG.00.0430`
- **INT01-09** (Tippfehler: venöse Blutentnahme ist nicht erfasst)
  - missed: `MISSING` on `AK.00.0020`
- **INT01-10** (Lokalanästhesie und weitere Zentimeter der Wundversorgung sind nicht erfasst)
  - missed: `MISSING` on `AA.20.0010`
  - missed: `MISSING` on `MK.15.0050`
- **INT01-11** (Verneinung als Falle, Gelenkinjektion ohne passende Tarifposition, Minuten stimmen nicht)
  - false positive: `MISSING` on `GG.00.0420`
- **INT01-14** (Geplante Spirometrie erfasst, Rhythmusstreifen mit falscher Menge)
  - missed: `UNSUPPORTED` on `TG.05.0030`
- **INT01-15** (Blutentnahme erfasst, vom Patienten abgelehnt)
  - missed: `UNSUPPORTED` on `AK.00.0020`
- **INT01-17** (Falsche Region erfasst: Hand statt Handgelenk)
  - missed: `MISSING` on `GG.00.0330`
  - missed: `UNSUPPORTED` on `GG.00.0340`
  - missed: `UNSUPPORTED` on `GG.00.0350`
- **INT03-13** (Langer Bericht, alles erfasst, mehrere Verneinungen als Falle)
  - false positive: `MISSING` on `AA.05.0060`
  - false positive: `MISSING` on `GG.00.0180`
  - false positive: `MISSING` on `GK.05.0020`
- **INT03-14** (Langer Bericht: Langzeit-EKG angelegt und nicht erfasst, Minuten falsch)
  - false positive: `MISSING` on `TK.00.0160`
  - missed: `MISSING` on `TK.00.0150`
- **INT03-15** (Umschreibung: Messung nach Salbutamol, Zuschlag Bronchodilatation fehlt)
  - missed: `MISSING` on `TG.05.0040`
- **INT03-16** (Tippfehler und Abkürzung: Sono der Schilddrüse ist nicht erfasst)
  - missed: `MISSING` on `GK.00.0090`
- **INT03-17** (Ergometrie erfasst, wegen Gerätedefekt verschoben)
  - missed: `UNSUPPORTED` on `TK.00.0110`
- **INT03-18** (Wundversorgung ausdrücklich ohne Lokalanästhesie, Lokalanästhesie erfasst)
  - missed: `UNSUPPORTED` on `AA.20.0010`
- **INT03-19** (Verbandswechsel nur mit Uhrzeiten dokumentiert, zu wenige Minuten erfasst)
  - missed: `QUANTITY` on `AK.00.0080`
- **INT03-20** (Dauer als Wort: Rhythmusstreifen über eine Viertelstunde, 5 Minuten erfasst)
  - missed: `QUANTITY` on `TK.00.0050`
- **INT03-21** (Schulter rechts zwei Aufnahmen, links eine: weitere Aufnahme für beide Seiten erfasst)
  - missed: `QUANTITY` on `GG.00.0250`
- **INT03-22** (Langer Bericht: Spirometrie erfasst und nicht erwähnt, Abszessinzision fehlt)
  - missed: `MISSING` on `MK.20.0010`
