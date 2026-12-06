# Eval report: mode `baseline`, catalogue 1.4c_260402

- Cases: 24 (21 with expected findings, 3 clean)
- Gold labels: `evals/gold_INT-*.json`
- Matching: (case, finding type, code)
- Precision 0.62, recall 0.24 (5 correct, 3 false positives, 16 missed)
- Result: PASSED (target: none, reference run)
- Split: `dev` (`evals/splits.json`)
- System: `keyword-baseline v1`

| Finding type | Precision | Recall | Correct | False positives | Missed | Positive cases | Negative cases |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `MISSING` | 0.33 | 0.17 | 1 | 2 | 5 | 6 | 18 |
| `UNSUPPORTED` | 1.00 | 0.25 | 2 | 0 | 6 | 8 | 16 |
| `QUANTITY` | 0.67 | 0.29 | 2 | 1 | 5 | 7 | 17 |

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
| `clean` | 3 | 0 | 0 | n/a | 0 |
| `direct` | 2 | 1 | 0 | 0.00 | 0 |
| `exclusion` | 1 | 1 | 0 | 0.00 | 0 |
| `flat_rate` | 1 | 1 | 0 | 0.00 | 1 |
| `long_text` | 3 | 2 | 1 | 0.50 | 0 |
| `mixed` | 2 | 2 | 0 | 0.00 | 1 |
| `negation` | 5 | 4 | 0 | 0.00 | 0 |
| `not_mentioned` | 3 | 3 | 2 | 0.67 | 0 |
| `quantity` | 9 | 9 | 2 | 0.22 | 1 |
| `side` | 1 | 1 | 0 | 0.00 | 0 |
| `synonym` | 6 | 5 | 1 | 0.20 | 2 |

## Error analysis per case

- **INT01-05** (Dokumentiertes EKG ist nicht erfasst)
  - missed: `MISSING` on `TK.00.0010`
- **INT01-07** (Abkürzung: Sono des ganzen Abdomens ist nicht erfasst)
  - false positive: `MISSING` on `AA.05.0060`
  - missed: `MISSING` on `GK.05.0010`
- **INT01-13** (Verneinung: Röntgen erfasst, laut Dokumentation darauf verzichtet)
  - missed: `UNSUPPORTED` on `GG.00.0160`
- **INT01-16** (Weitere Röntgenaufnahme erfasst, dokumentiert ist nur eine Aufnahme)
  - missed: `UNSUPPORTED` on `GG.00.0470`
- **INT01-21** (Drei Röntgenaufnahmen der LWS dokumentiert, zwei erfasst)
  - missed: `QUANTITY` on `GG.00.0110`
- **INT01-22** (Wundlänge 4 cm dokumentiert, 2 cm erfasst)
  - missed: `QUANTITY` on `MK.15.0050`
- **INT03-02** (Langer Bericht: Fahrradergometrie ist nicht erfasst)
  - missed: `MISSING` on `TK.00.0110`
- **INT03-03** (Fachbegriff: Dermatoskopie ist nicht erfasst)
  - false positive: `MISSING` on `AA.05.0080`
  - missed: `MISSING` on `MK.00.0020`
- **INT03-04** (Abkürzung: TTE ist nicht erfasst)
  - missed: `MISSING` on `TK.05.0010`
- **INT03-05** (Auswärts angefertigtes Röntgen ist erfasst)
  - missed: `UNSUPPORTED` on `GG.00.0160`
- **INT03-06** (Spirometrie ohne Bronchodilatation, Zuschlag ist erfasst)
  - missed: `UNSUPPORTED` on `TG.05.0040`
- **INT03-07** (Dauer nur als Beginn und Ende dokumentiert, zu wenige Minuten erfasst)
  - missed: `QUANTITY` on `AA.00.0020`
- **INT03-08** (Zwei Nägel extrahiert, einer erfasst)
  - missed: `QUANTITY` on `MK.20.0030`
- **INT03-09** (Beide Knie in zwei Ebenen, zweite Aufnahme nur für eine Seite erfasst)
  - missed: `QUANTITY` on `GG.00.0430`
- **INT03-11** (Pauschale neben Einzelleistungen, dazu Folgeminuten ohne Beleg)
  - false positive: `QUANTITY` on `AA.00.0020`
  - missed: `UNSUPPORTED` on `AA.00.0020`
- **INT03-12** (Ausschluss Ergometrie und Rhythmusstreifen, der Rhythmusstreifen ist zudem nicht dokumentiert)
  - missed: `UNSUPPORTED` on `TK.00.0050`
