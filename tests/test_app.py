"""Smoke test of the review app. Skipped where Streamlit (extra "app") is not installed."""

import json

import pytest
from conftest import REPO_ROOT, write_registry
from synthetic_workbook import FLAT_RATE_VERSION, TECHNICAL_VERSION, build_flat_rate_workbook
from test_cli import write_case

pytest.importorskip("streamlit")

from streamlit.testing.v1 import AppTest

from tarifcheck.cli import main
from tarifcheck.tariff_import import run_import

APP = str(REPO_ROOT / "app" / "review.py")


@pytest.fixture
def app_env(tmp_path, workbook_path, monkeypatch):
    """Synthetic tariff and two cases; the app reads all its paths from the environment."""
    data_dir = tmp_path / "tariff"
    data_dir.mkdir()
    flat_rates = build_flat_rate_workbook(tmp_path / "flat_rates.xlsx")
    write_registry(
        data_dir,
        {"test": (workbook_path, TECHNICAL_VERSION)},
        flat_rates=(flat_rates, FLAT_RATE_VERSION),
    )
    run_import("test", data_dir=data_dir, file=workbook_path, flat_rates_file=flat_rates)
    cases = tmp_path / "cases"
    cases.mkdir()
    write_case(cases, "T-1", [{"code": "ZZ.00.0010"}, {"code": "Z98.01A"}])
    write_case(cases, "T-2", [{"code": "ZZ.20.0020"}])
    monkeypatch.delenv("TARIFCHECK_TARIFF_VERSION", raising=False)
    monkeypatch.delenv("TARIFCHECK_SOURCE", raising=False)
    monkeypatch.setenv("TARIFCHECK_DATA_DIR", str(data_dir))
    monkeypatch.setenv("TARIFCHECK_CASES", str(cases))
    monkeypatch.setenv("TARIFCHECK_QUEUE", str(tmp_path / "review" / "queue.json"))
    monkeypatch.setenv("TARIFCHECK_SAMPLE_QUEUE", str(tmp_path / "sample" / "queue.json"))
    monkeypatch.setenv("TARIFCHECK_AUDIT", str(tmp_path / "audit" / "audit.jsonl"))
    return tmp_path


def start_app():
    return AppTest.from_file(APP, default_timeout=30).run()  # the first import is slow


def texts(app) -> str:
    elements = [*app.markdown, *app.caption, *app.header, *app.subheader, *app.info]
    return "\n".join(str(element.value) for element in elements)


def audit_lines(tmp_path):
    lines = (tmp_path / "audit" / "audit.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def test_first_start_builds_a_rules_queue_and_lists_the_cases(app_env):
    app = start_app()
    assert not app.exception
    assert "Demo mit synthetischen Fällen" in texts(app)
    assert "noch keine Review-Queue" in texts(app)
    rows = app.dataframe[0].value.to_dict("records")
    assert [(r["Fall"], r["Befunde Regeln"], r["Befunde Claude"], r["Offen"]) for r in rows] == [
        ("T-1", 1, "nicht geprüft", 1),
        ("T-2", 0, "nicht geprüft", 0),
    ]
    assert (app_env / "review" / "queue.json").is_file()
    assert [line["event"] for line in audit_lines(app_env)] == ["finding_queued"]


def test_case_view_shows_both_sections_and_a_decision_reaches_the_audit_log(app_env):
    app = start_app()
    app.selectbox(key="view").select("T-1").run()
    assert not app.exception
    page = texts(app)
    assert "Regelprüfung" in page and "Dokumentationsprüfung (Claude)" in page
    assert (
        "[1] FLAT_RATE_MIX · Z98.01A: Testpauschale A (ambulante Pauschale)" in page
        and "Entscheid: **Offen**" in page
    )
    assert "Beteiligt: ZZ.00.0010: Testkonsultation, erste 5 Min." in page
    services = app.dataframe[0].value.to_dict("records")
    assert services[1]["Bezeichnung"] == "Testpauschale A (ambulante Pauschale)"

    app.text_input[0].set_value("Pauschale ist korrekt").run()
    next(button for button in app.button if button.label == "Verwerfen").click().run()
    assert "Entscheid: **Verworfen" in texts(app)
    decision = audit_lines(app_env)[-1]
    assert (decision["event"], decision["decision"]) == ("decision", "rejected")
    assert decision["comment"] == "Pauschale ist korrekt" and decision["case_id"] == "T-1"

    next(button for button in app.button if "Fallliste" in button.label).click().run()
    assert app.selectbox(key="view").value == "Fallliste"
    rows = app.dataframe[0].value.to_dict("records")
    assert (rows[0]["Offen"], rows[0]["Entschieden"]) == (0, 1)


def test_documentation_findings_are_highlighted_in_the_text(app_env, monkeypatch):
    from test_cli import FakeClient, reported

    prompts = app_env / "prompts"
    prompts.mkdir()
    (prompts / "doc_check_v1.md").write_text("Synthetic instructions.")
    client = FakeClient([reported("UNSUPPORTED", "ZZ.00.0010", "Synthetischer Testfall")])
    monkeypatch.setattr("tarifcheck.cli._make_client", lambda: client)
    monkeypatch.delenv("TARIFCHECK_MODEL", raising=False)
    arguments = ["--data-dir", str(app_env / "tariff"), "queue", "--with-claude", "--case", "T-1"]
    arguments += ["--cases", str(app_env / "cases"), "--prompts", str(prompts)]
    arguments += ["--queue", str(app_env / "review" / "queue.json")]
    arguments += ["--audit", str(app_env / "audit" / "audit.jsonl")]
    assert main(arguments) == 0

    app = start_app()
    app.selectbox(key="view").select("T-1").run()
    assert not app.exception
    page = texts(app)
    assert "<mark>Synthetischer Testfall</mark><sup>[2]</sup>." in page
    assert "Modell claude-sonnet-5-5, Prompt v1" in page
    assert "[2] UNSUPPORTED · ZZ.00.0010: Testkonsultation, erste 5 Min." in page


def test_a_click_on_the_case_column_opens_that_case(app_env):
    """The selection callback of the table, called the way Streamlit calls it."""
    import importlib.util

    import streamlit as st

    spec = importlib.util.spec_from_file_location("review_app", APP)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # renders once in bare mode

    def click(*cells):
        st.session_state["table"] = {"selection": {"cells": list(cells)}}
        module._open_selected_case("table", ["T-1", "T-2"])
        return st.session_state.get("view")

    assert click((1, "Thema")) is None  # only the case column opens a case
    assert click((1, "Fall")) == "T-2"
    assert click() == "T-2"  # deselecting changes nothing


def test_without_a_local_queue_the_committed_sample_is_shown(app_env):
    from tarifcheck.cli import load_tariff
    from tarifcheck.review import build_queue, load_review_cases, save_queue

    catalog, flat_rates = load_tariff(None, app_env / "tariff")
    cases = load_review_cases(app_env / "cases")
    save_queue(build_queue(cases, catalog, flat_rates), app_env / "sample" / "queue.json")

    app = start_app()
    assert not app.exception
    assert "Beispiel-Queue aus dem Repository" in texts(app)
    assert "noch keine Review-Queue" not in texts(app)
    assert len(app.dataframe[0].value) == 2
    assert not (app_env / "review" / "queue.json").exists()  # the sample is not copied
    start_app()
    assert [line["event"] for line in audit_lines(app_env)] == ["finding_queued"]  # logged once


def test_the_app_reads_the_cases_through_the_mock_when_it_is_the_source(app_env, monkeypatch):
    pytest.importorskip("mcp")
    monkeypatch.setenv("TARIFCHECK_SOURCE", "sap_mock")
    app = start_app()
    assert not app.exception
    assert "Quelle: SAP-Mock (MCP, synthetische Daten)" in texts(app)
    rows = app.dataframe[0].value.to_dict("records")
    assert [(row["Fall"], row["Befunde Regeln"]) for row in rows] == [("T-1", 1), ("T-2", 0)]
