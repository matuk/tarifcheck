"""Synthetic workbook in the layout of the OAAT catalogue file, for offline tests.

All positions live in the fake chapter ZZ, which does not exist in TARDOC. Nothing
here is taken from the real catalogue. ``tests/fixtures/mini_catalog.json`` is the
import of this workbook; regenerate it after a change with:

    python tests/synthetic_workbook.py
"""

from datetime import datetime
from pathlib import Path

from openpyxl import Workbook

TECHNICAL_VERSION = "0.0t_000000"
FIXTURE_PATH = Path(__file__).parent / "fixtures" / "mini_catalog.json"

CR = "_x000D_\n"  # line separator as found in the OAAT file
CHAPTER_RULE = (
    "Für alle Tarifpositionen des (Unter-) Kapitels ZZ.00 gilt: "
    "Nicht kumulierbar mit ZZ.10.0010 Testeingriff, pro Seite"
)
GROUP_RULE = (
    "Für alle Tarifpositionen der Leistungsgruppe LG-901 gilt: "
    "Kumulierbar mit ZZ.00 Testgrundleistungen"
)

# Fixtures for the rule check (INT-02). ZZ.30: a chapter prohibition that a service-group
# permission lifts (GI-16), that a position prohibition restores (tie, A-02), or that
# simply holds. ZZ.50: a chapter that excludes itself.
LIFTED_CHAPTER_RULE = (
    "Für alle Tarifpositionen des (Unter-) Kapitels ZZ.30 gilt: "
    "Nicht kumulierbar mit ZZ.20.0020 Testleistung ohne Regeln"
)
LIFTING_GROUP_RULE = (
    "Für alle Tarifpositionen der Leistungsgruppe LG-903 gilt: "
    "Kumulierbar mit ZZ.20.0020 Testleistung ohne Regeln"
)
SELF_EXCLUDING_CHAPTER_RULE = (
    "Für alle Tarifpositionen des (Unter-) Kapitels ZZ.50 gilt: "
    "Nicht kumulierbar mit ZZ.50 Testausschlüsse"
)

POSITION_HEADER = [
    "L-Nummer", "Bezeichnung\n", "Interpretation\n", "AL (normiert)", "IPL (normiert)",
    "Qualitative Dignität", "Pflichtleistung", "Typ", "Parent", "Kapitel \n",
    "Vorgängerposition", "Sparte", "Zeit LieS", "Zeit Raum ", "Wechselzeit",
    "Interventions-Aufwandklasse (IAK)", "Regeln bezogen auf die Tarifmechanik",
]  # fmt: skip


def _position(code, title, kind, rules, *, parent=None, al=10.5, ipl=8, changeover=None):
    return [
        code, title, "\\-", al, ipl, "9999 Alle", "Pflichtleistung", kind, parent, code[:5],
        "00.0010" + CR + "00.0020", "0001", 5, 5, changeover, None, CR.join(rules) or None,
    ]  # fmt: skip


POSITIONS = [
    _position(
        "ZZ.00.0010",
        "Testkonsultation, erste 5 Min.",
        "H",
        ["<= 1 Mal pro Sitzung", "Nicht kumulierbar mit ZZ.00.0030 Testbesuch", CHAPTER_RULE],
    ),
    _position(
        "ZZ.00.0020",
        "+ Testkonsultation, jede weitere 1 Min.",
        "Z",
        ["<= 15 Mal pro Sitzung", "Zuschlag zu ZZ.00.0010 Testkonsultation", CHAPTER_RULE],
        parent="ZZ.00.0010",
    ),
    _position(
        "ZZ.00.0030",
        "Testbesuch, erste 5 Min.",
        "H",
        ["Nicht kumulierbar mit ZZ.00.0010 Testkonsultation", CHAPTER_RULE],
    ),
    _position(
        "ZZ.10.0010",
        "Testeingriff, pro Seite",
        "H",
        [
            "<= 1 Mal pro Seite",
            "Bei dieser Leistung muss die Seite angegeben werden.",
            "weiblich",
            "&ge; 16 Jahre (-30 Tage)",
            "<= 2 Mal pro 90 Tage",
            GROUP_RULE,
        ],
    ),
    _position(
        "ZZ.10.0020",
        "Testwechselzeit",
        "R",
        [
            "Nur kumulierbar mit ZZ.10.0010 Testeingriff, pro Seite",
            "Kumulierbar mit LG-901 Positionen, kumulierbar mit Testleistungen "
            "aus den Kapiteln [ZZ.00]",
        ],
        changeover=10,
    ),
    _position(
        "ZZ.20.0010",
        "(+) 25%-Testzuschlag",
        "B",
        ["Eine Testregel ohne bekanntes Muster", GROUP_RULE],
        al=None,
        ipl=None,
    ),
    _position("ZZ.20.0020", "Testleistung ohne Regeln", "H", []),
    _position("ZZ.20.0030", "Testleistung ohne Regelzeile, pro Seite", "H", []),
    _position(
        "ZZ.30.0010",
        "Testuntersuchung beim Knaben bis 7 Jahren",
        "H",
        ["männlich", "<= 7 Jahre (+30 Tage)", LIFTED_CHAPTER_RULE, LIFTING_GROUP_RULE],
    ),
    _position("ZZ.30.0020", "Testuntersuchung ohne Gruppe", "H", [LIFTED_CHAPTER_RULE]),
    _position(
        "ZZ.30.0030",
        "Testuntersuchung mit eigenem Verbot",
        "H",
        [
            "Nicht kumulierbar mit ZZ.20.0020 Testleistung ohne Regeln",
            LIFTED_CHAPTER_RULE,
            LIFTING_GROUP_RULE,
        ],
    ),
    _position("ZZ.40.0010", "Testserie", "H", ["<= 3 Mal pro Sitzung"]),
    _position(
        "ZZ.40.0020",
        "+ Testzuschlag pro Serie",
        "Z",
        ["<= 2 Mal pro Hauptleistung", "Zuschlag zu ZZ.40.0010 Testserie"],
        parent="ZZ.40.0010",
    ),
    _position("ZZ.40.0030", "Testbefundung", "R", ["<= 1 Mal pro Hauptleistung"]),
    # "Parent" names more main services than "Zuschlag zu" (open question A-04).
    _position(
        "ZZ.40.0040",
        "+ Testzuschlag mit zwei Hauptleistungen",
        "Z",
        ["Zuschlag zu ZZ.40.0010 Testserie"],
        parent="ZZ.40.0010" + CR + "ZZ.10.0010",
    ),
    _position("ZZ.50.0010", "Testausschluss A", "H", [SELF_EXCLUDING_CHAPTER_RULE]),
    _position("ZZ.50.0020", "Testausschluss B", "H", [SELF_EXCLUDING_CHAPTER_RULE]),
]

CHAPTERS = [
    ("Z", "Testkapitel"),
    ("ZZ", "Testleistungen"),
    ("ZZ.00", "Testgrundleistungen"),
    ("ZZ.10", "Testeingriffe"),
    ("ZZ.20", "Testzuschläge"),
    ("ZZ.30", "Testuntersuchungen"),
    ("ZZ.40", "Testserien"),
    ("ZZ.50", "Testausschlüsse"),
]
# LG-902 lists a whole chapter as a member, as LG-201 does in the OAAT file.
SERVICE_GROUPS = [
    ("LG-901", "Testgruppe", "ZZ.10.0010" + CR + "ZZ.20.0010"),
    ("LG-902", "Testgruppe mit Kapitel", "ZZ.00.0030" + CR + "ZZ.10"),
    ("LG-903", "Testgruppe mit Erlaubnis", "ZZ.30.0010" + CR + "ZZ.30.0030"),
]
GENERAL_INTERPRETATIONS = [
    (6, "Testleistungstypen", "Synthetischer Text."),
    (15, "Testregeln zur Anwendung", "Synthetischer Text." + CR + "Zweite Zeile."),
    (16, "Testrangfolge der Regeln", "Synthetischer Text."),
    (17, "Testregel zur Seitenangabe", "Synthetischer Text."),
]


def _sheet(workbook, name, header, rows, version):
    sheet = workbook.create_sheet(name)
    sheet.append([])
    sheet.append([None, datetime(2000, 1, 2), name])
    sheet.append([None, f"TARDOC {version}"])
    sheet.append([])
    sheet.append([None, *header])
    for row in rows:
        sheet.append([None, *row])
    for _ in range(3):  # the OAAT file has trailing empty rows
        sheet.append([None] * (len(header) + 1))


def build_workbook(path: Path, *, version: str = TECHNICAL_VERSION, positions=None) -> Path:
    workbook = Workbook()
    contents = workbook.active
    contents.title = "Inhalt"
    contents.append([None, f"TARDOC Katalog, Tarifversion {version}"])
    contents.append([None, "Gültig ab: ", datetime(2000, 1, 1)])
    contents.append([None, "Export vom:", datetime(2000, 1, 2)])
    _sheet(
        workbook,
        "Generelle Interpretationen",
        ["GI-Nr.", "Bezeichnung", "Interpretation"],
        GENERAL_INTERPRETATIONS,
        version,
    )
    _sheet(workbook, "Kapitel", ["Kapitel Nr.", "Bezeichnung"], CHAPTERS, version)
    _sheet(workbook, "Tarifpositionen", POSITION_HEADER, positions or POSITIONS, version)
    _sheet(
        workbook, "Leistungsgruppen", ["LG-Nr.", "Bezeichung", "L-Nummer"], SERVICE_GROUPS, version
    )
    workbook.save(path)
    return path


FLAT_RATE_VERSION = "v0.0t"
# Made-up codes in the made-up chapters Cap98 and Cap99; real flat rates end at Cap23.
FLAT_RATES = [
    ("Cap98: Testkapitel", None),
    ("Z98.01A", "Testpauschale A"),
    ("Z98.01B", "Testpauschale B"),
    ("Cap99: Zweites Testkapitel", None),
    ("Z99.10A", "Testpauschale C"),
    ("[1]", "Eine Fussnote wie in der OAAT-Datei"),
]


def build_flat_rate_workbook(path: Path, *, version: str = FLAT_RATE_VERSION, rows=None) -> Path:
    """Workbook in the layout of the OAAT catalogue of outpatient flat rates (Annex A1)."""
    workbook = Workbook()
    workbook.active.title = "Inhalt"
    sheet = workbook.create_sheet("Tarifkatalog")
    sheet.append([])
    sheet.append([None, datetime(2000, 1, 2), "Katalog der Testpauschalen"])
    sheet.append([None, version])
    sheet.append([])
    sheet.append([None, "Tarifposition", "Bezeichnung der Tarifposition", "Hinweis", "Taxpunkte"])
    sheet.append([None, "I", "II", "III", "IV"])
    sheet.append([])
    for code, title in rows or FLAT_RATES:
        sheet.append([None, code, title, "", "100.5" if title else None])
    sheet.append([None] * 5)
    workbook.save(path)
    return path


def synthetic_flat_rate_source(**overrides):
    from tarifcheck.tariff_import import FlatRateSource

    values = {
        "version": "test",
        "file": "synthetic_test_flat_rates.xlsx",
        "printed_version": FLAT_RATE_VERSION,
        "url": "https://example.invalid/synthetic_test_flat_rates.xlsx",
        "sha256": "0" * 64,
    }
    return FlatRateSource(**(values | overrides))


def synthetic_source(**overrides):
    from tarifcheck.tariff_import import TariffSource

    values = {
        "version": "test",
        "file": "synthetic_test_catalogue.xlsx",
        "technical_version": TECHNICAL_VERSION,
        "url": "https://example.invalid/synthetic_test_catalogue.xlsx",
        "sha256": "0" * 64,
    }
    return TariffSource(**(values | overrides))


def build_mini_catalog(tmp_dir: Path) -> str:
    from tarifcheck.catalog import dump_catalog
    from tarifcheck.tariff_import import build_catalog

    catalog, _ = build_catalog(build_workbook(tmp_dir / "synthetic.xlsx"), synthetic_source())
    return dump_catalog(catalog)


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        FIXTURE_PATH.write_text(build_mini_catalog(Path(tmp)), encoding="utf-8")
    print(f"written {FIXTURE_PATH}")
