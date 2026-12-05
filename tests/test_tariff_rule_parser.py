import pytest

from tarifcheck.catalog import Age, Limit, Ref, RefKind, Rule, RuleKind, RuleSource
from tarifcheck.tariff_rule_parser import parse_rule_line, split_scope

CODE = "ZZ.00.0010"


def parse(line: str) -> Rule:
    source = RuleSource(sheet="Tarifpositionen", column="Regeln", code=CODE, line=1)
    return parse_rule_line(line, rule_id=f"{CODE}/1", position_code=CODE, source=source)


def position(ref: str) -> Ref:
    return Ref(kind=RefKind.POSITION, ref=ref)


def chapter(ref: str) -> Ref:
    return Ref(kind=RefKind.CHAPTER, ref=ref)


def group(ref: str) -> Ref:
    return Ref(kind=RefKind.SERVICE_GROUP, ref=ref)


@pytest.mark.parametrize(
    ("line", "kind"),
    [
        ("Nicht kumulierbar mit ZZ.00.0030 Testbesuch, erste 5 Min.", RuleKind.NOT_CUMULABLE),
        ("Kumulierbar mit ZZ.00.0030 Testbesuch", RuleKind.CUMULABLE),
        ("Nur kumulierbar mit ZZ.00.0030 Testbesuch", RuleKind.ONLY_CUMULABLE),
        ("Zuschlag zu ZZ.00.0030 Testbesuch", RuleKind.SUPPLEMENT_TO),
    ],
)
def test_rules_with_a_position_target(line, kind):
    rule = parse(line)
    assert rule.kind is kind
    assert rule.targets == (position("ZZ.00.0030"),)
    assert rule.in_demo
    assert not rule.needs_interpretation
    assert rule.scope == position(CODE)


@pytest.mark.parametrize(
    ("text", "target"),
    [
        ("ZZ.10 Testeingriffe", chapter("ZZ.10")),
        ("ZZ Testleistungen", chapter("ZZ")),
        ("Z Testkapitel", chapter("Z")),
        ("LG-901 Testgruppe (mit Klammer)", group("LG-901")),
        ("LG-901", group("LG-901")),
    ],
)
def test_chapter_and_service_group_targets(text, target):
    rule = parse(f"Nicht kumulierbar mit {text}")
    assert rule.targets == (target,)
    assert not rule.needs_interpretation


def test_title_of_a_position_target_is_not_read_as_further_targets():
    rule = parse("Kumulierbar mit ZZ.00.0030 Test, die mit [ZZ.10] kumulierbar mit (ZZ.10.0010)")
    assert rule.targets == (position("ZZ.00.0030"),)
    assert not rule.needs_interpretation


@pytest.mark.parametrize(
    ("line", "targets"),
    [
        (
            "Nur kumulierbar mit LG-901 Positionen, kumulierbar mit Testleistungen "
            "aus den Kapiteln [ZZ.00], [ZZ.10]",
            (group("LG-901"), chapter("ZZ.00"), chapter("ZZ.10")),
        ),
        (
            "Kumulierbar mit LG-901 Positionen, kumulierbar mit (ZZ.10.0010) Testeingriff",
            (group("LG-901"), position("ZZ.10.0010")),
        ),
        (
            "Kumulierbar mit LG-901 Positionen, die mit der Testleistung [ZZ.20] kumulierbar sind",
            (group("LG-901"), chapter("ZZ.20")),
        ),
    ],
)
def test_composite_targets_are_recorded_and_flagged(line, targets):
    rule = parse(line)
    assert rule.targets == targets
    assert rule.needs_interpretation


def test_unreadable_target_is_flagged_and_not_applied():
    rule = parse("Nicht kumulierbar mit allen übrigen Testleistungen")
    assert rule.kind is RuleKind.NOT_CUMULABLE
    assert rule.targets == ()
    assert rule.needs_interpretation
    assert not rule.in_demo


@pytest.mark.parametrize(
    ("line", "limit", "in_demo"),
    [
        ("<= 1 Mal pro Sitzung", Limit(op="<=", value=1, counted="Mal", per="Sitzung"), True),
        ("<= 15 Mal pro Sitzung", Limit(op="<=", value=15, counted="Mal", per="Sitzung"), True),
        ("<= 2 Mal pro Seite", Limit(op="<=", value=2, counted="Mal", per="Seite"), True),
        (
            "<= 3 Mal pro Hauptleistung",
            Limit(op="<=", value=3, counted="Mal", per="Hauptleistung"),
            True,
        ),
        ("<= 2 Mal pro 90 Tage", Limit(op="<=", value=2, counted="Mal", per="90 Tage"), False),
        ("<= 1 Mal pro Tag", Limit(op="<=", value=1, counted="Mal", per="Tag"), False),
        ("<= 1 Mal pro Probe", Limit(op="<=", value=1, counted="Mal", per="Probe"), False),
        (
            "<= 4 Sitzungen pro 360 Tage",
            Limit(op="<=", value=4, counted="Sitzung", per="360 Tage"),
            False,
        ),
        (
            "<= 1 Mal pro Region und Seite",
            Limit(op="<=", value=1, counted="Mal", per="Region und Seite"),
            False,
        ),
    ],
)
def test_quantity_limits(line, limit, in_demo):
    rule = parse(line)
    assert rule.kind is RuleKind.QUANTITY
    assert rule.limit == limit
    assert rule.in_demo is in_demo


@pytest.mark.parametrize(
    ("line", "age"),
    [
        ("<= 16 Jahre (+30 Tage)", Age(op="<=", value=16, unit="years", tolerance_days=30)),
        ("&ge; 16 Jahre (-30 Tage)", Age(op=">=", value=16, unit="years", tolerance_days=-30)),
        ("< 1 Monat (+7 Tage)", Age(op="<", value=1, unit="months", tolerance_days=7)),
        ("< 6 Monate (+7 Tage)", Age(op="<", value=6, unit="months", tolerance_days=7)),
        ("&ge; 5 Wochen (-0 Tage)", Age(op=">=", value=5, unit="weeks", tolerance_days=0)),
        ("> 75 Jahre", Age(op=">", value=75, unit="years")),
    ],
)
def test_age_rules(line, age):
    rule = parse(line)
    assert rule.kind is RuleKind.AGE
    assert rule.age == age
    assert rule.in_demo


def test_raw_line_is_kept_as_printed():
    assert parse("&ge; 16 Jahre (-30 Tage)").raw == "&ge; 16 Jahre (-30 Tage)"


@pytest.mark.parametrize(("line", "sex"), [("weiblich", "female"), ("männlich", "male")])
def test_sex_rules(line, sex):
    rule = parse(line)
    assert rule.kind is RuleKind.SEX
    assert rule.sex == sex


@pytest.mark.parametrize("ending", [".", ""])
def test_side_required(ending):
    rule = parse(f"Bei dieser Leistung muss die Seite angegeben werden{ending}")
    assert rule.kind is RuleKind.SIDE_REQUIRED
    assert rule.in_demo


@pytest.mark.parametrize(
    "line",
    [
        "Eine Testregel ohne bekanntes Muster",
        "weiblich oder männlich",
        "<= 1 Mal",
        "Die Seite sollte angegeben werden",
        "Nicht kumulierbar",
    ],
)
def test_unknown_lines_are_kept_but_never_applied(line):
    rule = parse(line)
    assert rule.kind is RuleKind.OTHER
    assert rule.raw == line
    assert not rule.in_demo
    assert rule.limit is None and rule.age is None and rule.sex is None and rule.targets == ()


def test_chapter_scope():
    rule = parse(
        "Für alle Tarifpositionen des (Unter-) Kapitels ZZ.00 gilt: "
        "Nicht kumulierbar mit ZZ.10.0010 Testeingriff"
    )
    assert rule.scope == chapter("ZZ.00")
    assert rule.kind is RuleKind.NOT_CUMULABLE
    assert rule.targets == (position("ZZ.10.0010"),)


def test_service_group_scope():
    rule = parse(
        "Für alle Tarifpositionen der Leistungsgruppe LG-901 gilt: Kumulierbar mit ZZ.00 Test"
    )
    assert rule.scope == group("LG-901")
    assert rule.kind is RuleKind.CUMULABLE
    assert rule.targets == (chapter("ZZ.00"),)


def test_scoped_quantity_rule():
    rule = parse("Für alle Tarifpositionen des (Unter-) Kapitels ZZ gilt: <= 1 Mal pro Sitzung")
    assert rule.scope == chapter("ZZ")
    assert rule.kind is RuleKind.QUANTITY


def test_split_scope_without_prefix():
    assert split_scope("<= 1 Mal pro Sitzung") == (None, "<= 1 Mal pro Sitzung")
