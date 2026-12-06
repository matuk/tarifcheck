"""Review app (INT-04): case and findings on one page, a decision per finding.

    streamlit run app/review.py

German UI. The app reads the review queue and writes only to the audit log. It
never calls a model: ``python -m tarifcheck queue --with-claude`` fills the queue.
Demo with synthetic cases; findings are suggestions for review.
"""

import html
import os
from collections.abc import Callable
from functools import partial
from pathlib import Path

import streamlit as st

from tarifcheck.cases import DEFAULT_CASES_DIR, Case
from tarifcheck.catalog import DEFAULT_DATA_DIR, Catalog, FlatRateCatalog
from tarifcheck.cli import load_tariff
from tarifcheck.findings import Evidence, Finding
from tarifcheck.review import (
    COMMENT,
    CONFIRMED,
    DEFAULT_AUDIT_PATH,
    DEFAULT_QUEUE_PATH,
    REJECTED,
    SAMPLE_QUEUE_PATH,
    AuditLog,
    Queue,
    QueueEntry,
    ReviewState,
    build_queue,
    finding_id,
    highlight,
    load_queue,
    load_review_cases,
    save_queue,
    summarize,
)
from tarifcheck.sources import SOURCE_FILE, SOURCE_SAP_MOCK, source_name

ENV_QUEUE = "TARIFCHECK_QUEUE"
ENV_SAMPLE_QUEUE = "TARIFCHECK_SAMPLE_QUEUE"
ENV_AUDIT = "TARIFCHECK_AUDIT"
ENV_CASES = "TARIFCHECK_CASES"
ENV_DATA_DIR = "TARIFCHECK_DATA_DIR"

CASE_LIST = "Fallliste"
NOTICE = (
    "Demo mit synthetischen Fällen. Befunde sind Hinweise zur Prüfung, "
    "keine Aussage zur Abrechnung."
)
DECISION_LABELS = {CONFIRMED: "Bestätigt", REJECTED: "Verworfen", None: "Offen"}
SIDE_LABELS = {"L": "links", "R": "rechts", None: "-"}
NOT_CHECKED = "nicht geprüft"
TABLE_GENERATION = "table_generation"
SOURCE_LABELS = {SOURCE_FILE: "Dateien", SOURCE_SAP_MOCK: "SAP-Mock (MCP, synthetische Daten)"}
CASE_COLUMN = "Fall"


type TitleLookup = Callable[[str], str]


def _path(variable: str, default: Path) -> Path:
    return Path(os.environ.get(variable) or default)


@st.cache_resource
def _tariff(data_dir: str) -> tuple[Catalog, FlatRateCatalog | None]:
    return load_tariff(None, Path(data_dir))


def _load_or_build_queue(
    path: Path, sample: Path, cases: list[Case], catalog, flat_rates, log
) -> tuple[Queue, Path]:
    """The local queue, else the committed sample, else a new one from the rule check.

    One command starts the app in every case. Returns the queue and the file it is from.
    """
    if path.is_file():
        return load_queue(path), path
    if sample.is_file():
        queue = load_queue(sample)
        log.record_queue(queue)  # logs each finding once, however often the app starts
        return queue, sample
    queue = build_queue(cases, catalog, flat_rates)
    save_queue(queue, path)
    log.record_queue(queue)
    st.session_state["queue_built"] = True
    return queue, path


def _sample_notice(queue: Queue) -> str:
    checks = sorted(
        {
            f"{e.doc_check.model}, Prompt {e.doc_check.prompt_version}"
            for e in queue.entries
            if e.doc_check
        }
    )
    dates = sorted({entry.checked_at[:10] for entry in queue.entries})
    doc = f" und Dokumentationsprüfung ({'; '.join(checks)})" if checks else ""
    when = f" vom {dates[-1]}" if dates else ""
    return (
        f"Beispiel-Queue aus dem Repository{when}: Regelprüfung{doc}. "
        "Eigene Prüfung: python -m tarifcheck queue [--with-claude]"
    )


def _load_cases(source: str, directory: Path, data_dir: Path, catalog_version: str) -> list[Case]:
    """Files are read on every run. The mock is read once: each read starts a server."""
    if source == SOURCE_FILE:
        return load_review_cases(directory, data_dir=data_dir, catalog_version=catalog_version)
    return _load_cases_once(source, str(directory), str(data_dir), catalog_version)


@st.cache_resource
def _load_cases_once(source: str, directory: str, data_dir: str, catalog_version: str):
    return load_review_cases(
        Path(directory), data_dir=Path(data_dir), catalog_version=catalog_version
    )


def _title(code: str, catalog: Catalog, flat_rates: FlatRateCatalog | None) -> str:
    if catalog.has_code(code):
        return catalog.get(code).title
    if flat_rates is not None and flat_rates.has_code(code):
        return f"{flat_rates.get(code).title} (ambulante Pauschale)"
    return "nicht im Katalog"


# --- case list --------------------------------------------------------------------------


def _open_case(view: str) -> None:
    """Callback: switch the view. Runs before the script, so it may set the selectbox."""
    st.session_state["view"] = view
    st.session_state[TABLE_GENERATION] = st.session_state.get(TABLE_GENERATION, 0) + 1


def _open_selected_case(table_key: str, case_ids: list[str]) -> None:
    """A click on a cell of the column "Fall" opens that case; other cells do nothing."""
    cells = st.session_state[table_key]["selection"]["cells"]
    if cells and cells[0][1] == CASE_COLUMN:
        _open_case(case_ids[cells[0][0]])


def _show_case_list(cases: dict[str, Case], queue: Queue, states: dict[str, ReviewState]) -> None:
    st.header(CASE_LIST)
    only_open = st.toggle("Nur Fälle mit offenen Befunden", key="only_open")
    rows = []
    for entry in queue.entries:
        summary = summarize(entry, states)
        if only_open and not summary.open:
            continue
        doc = NOT_CHECKED if summary.doc_findings is None else str(summary.doc_findings)
        rows.append(
            {
                CASE_COLUMN: entry.case_id,
                "Thema": cases[entry.case_id].focus,
                "Befunde Regeln": summary.rule_findings,
                "Befunde Claude": doc,
                "Offen": summary.open,
                "Entschieden": summary.decided,
            }
        )
    total = sum(row["Offen"] for row in rows)
    st.caption(
        f"{len(rows)} Fälle, {total} offene Befunde. Ein Klick auf die Fallnummer öffnet den Fall."
    )
    # A new key per opened case, so the table comes back without a selected row.
    key = f"case_table_{st.session_state.get(TABLE_GENERATION, 0)}"
    st.dataframe(
        rows,
        hide_index=True,
        width="stretch",
        key=key,
        on_select=partial(_open_selected_case, key, [row[CASE_COLUMN] for row in rows]),
        selection_mode="single-cell",  # no checkbox column
    )


# --- case view --------------------------------------------------------------------------


def _documentation_html(case: Case, entry: QueueEntry, numbers: dict[str, int]) -> str:
    parts = []
    for segment in highlight(case.documentation, entry.doc_findings):
        text = html.escape(segment.text).replace("\n", "<br>")
        if segment.finding_ids:
            labels = ", ".join(str(numbers[identifier]) for identifier in segment.finding_ids)
            text = f"<mark>{text}</mark><sup>[{labels}]</sup>"
        parts.append(text)
    return f'<div style="line-height:1.7">{"".join(parts)}</div>'


def _decide(log: AuditLog, finding: Finding, decision: str, comment_key: str) -> None:
    comment = st.session_state.get(comment_key, "")
    if decision == COMMENT and not comment.strip():
        return
    log.record_decision(finding, decision, comment)
    st.session_state[comment_key] = ""


def _show_finding(
    finding: Finding, number: int, state: ReviewState, log: AuditLog, title_of: TitleLookup
) -> None:
    identifier = finding_id(finding)
    with st.container(border=True):
        heading = f"[{number}] {finding.type.value} · {finding.code}: {title_of(finding.code)}"
        st.markdown(f"**{heading}**")
        for code in finding.related_codes:
            st.caption(f"Beteiligt: {code}: {title_of(code)}")
        # The message and the catalogue line it rests on, as one statement.
        rule = f" Regel im Katalog: «{finding.rule_text}»" if finding.rule_text else ""
        st.write(finding.message + rule)
        if finding.quote:
            st.markdown(f"Zitat: «{finding.quote}»")
        elif finding.evidence is Evidence.NOT_DOCUMENTED:
            st.markdown("Beleg: nicht dokumentiert (die Leistung kommt im Text nicht vor)")
        if finding.billed_quantity is not None and finding.documented_quantity is not None:
            st.markdown(
                f"Erfasst: {finding.billed_quantity}, dokumentiert: {finding.documented_quantity}"
            )
        for assumption in finding.assumptions:
            st.badge(f"Annahme {assumption}", color="orange")
        origin = [f"Katalog {finding.catalog_version}"]
        if finding.rule_id:
            origin.append(f"Regel-ID {finding.rule_id}")
        if finding.sources:
            origin.append("Quellen: " + ", ".join(finding.sources))
        if finding.model:
            origin.append(f"Modell {finding.model}, Prompt {finding.prompt_version}")
        st.caption(" · ".join(origin))

        status = DECISION_LABELS[state.decision]
        if state.decided_at:
            status += f" am {state.decided_at[:16].replace('T', ' ')} UTC"
        st.markdown(f"Entscheid: **{status}**")
        for comment in state.comments:
            st.caption(f"Kommentar: {comment}")
        comment_key = f"comment_{identifier}"
        st.text_input("Kommentar (optional)", key=comment_key)
        confirm, reject, note = st.columns(3)
        arguments = (log, finding)
        confirm.button(
            "Bestätigen", key=f"confirm_{identifier}", on_click=_decide,
            args=(*arguments, CONFIRMED, comment_key),
        )  # fmt: skip
        reject.button(
            "Verwerfen", key=f"reject_{identifier}", on_click=_decide,
            args=(*arguments, REJECTED, comment_key),
        )  # fmt: skip
        note.button(
            "Nur kommentieren", key=f"comment_button_{identifier}", on_click=_decide,
            args=(*arguments, COMMENT, comment_key),
        )  # fmt: skip


def _show_case(
    case: Case,
    entry: QueueEntry,
    states: dict[str, ReviewState],
    log: AuditLog,
    catalog: Catalog,
    flat_rates: FlatRateCatalog | None,
) -> None:
    st.button("← Zur Fallliste", on_click=_open_case, args=(CASE_LIST,))
    st.header(f"Fall {case.id}")
    st.caption(case.focus)

    def title_of(code: str) -> str:
        return _title(code, catalog, flat_rates)

    numbers = {finding_id(f): index for index, f in enumerate(entry.findings, start=1)}
    left, right = st.columns(2, gap="large")

    with left:
        st.subheader("Dokumentation")
        st.markdown(_documentation_html(case, entry, numbers), unsafe_allow_html=True)
        st.subheader("Erfasste Leistungen")
        services = [
            {
                "Code": item.code,
                "Bezeichnung": title_of(item.code),
                "Menge": item.quantity,
                "Seite": SIDE_LABELS[item.side.value if item.side else None],
            }
            for item in case.services
        ]
        st.dataframe(services, hide_index=True, width="stretch")

    with right:
        st.subheader("Regelprüfung")
        st.caption(f"Deterministisch, Katalog {entry.catalog_version}")
        if not entry.rule_findings:
            st.write("Keine Befunde.")
        for finding in entry.rule_findings:
            identifier = finding_id(finding)
            state = states.get(identifier, ReviewState())
            _show_finding(finding, numbers[identifier], state, log, title_of)

        st.subheader("Dokumentationsprüfung (Claude)")
        if entry.doc_check_error:
            st.warning(f"Die Prüfung ergab keine verwertbare Antwort: {entry.doc_check_error}")
        elif entry.doc_check is None:
            st.info(
                "Für diesen Fall ist die Dokumentationsprüfung nicht gelaufen. "
                "Start: python -m tarifcheck queue --with-claude"
            )
        else:
            check = entry.doc_check
            st.caption(f"Modell {check.model}, Prompt {check.prompt_version}")
            if not entry.doc_findings:
                st.write("Keine Befunde.")
            if entry.dropped:
                dropped = sum(entry.dropped.values())
                st.caption(f"{dropped} gemeldete Befunde ohne gültigen Beleg wurden verworfen.")
        for finding in entry.doc_findings:
            identifier = finding_id(finding)
            state = states.get(identifier, ReviewState())
            _show_finding(finding, numbers[identifier], state, log, title_of)


def main() -> None:
    st.set_page_config(page_title="tarifcheck: Review", layout="wide")
    st.title("tarifcheck: Review")
    st.caption(NOTICE)

    catalog, flat_rates = _tariff(str(_path(ENV_DATA_DIR, DEFAULT_DATA_DIR)))
    data_dir = _path(ENV_DATA_DIR, DEFAULT_DATA_DIR)
    loaded = _load_cases(
        source_name(), _path(ENV_CASES, DEFAULT_CASES_DIR), data_dir, catalog.meta.technical_version
    )
    cases = {case.id: case for case in loaded}
    log = AuditLog(_path(ENV_AUDIT, DEFAULT_AUDIT_PATH))
    sample_path = _path(ENV_SAMPLE_QUEUE, SAMPLE_QUEUE_PATH)
    queue, queue_path = _load_or_build_queue(
        _path(ENV_QUEUE, DEFAULT_QUEUE_PATH),
        sample_path,
        list(cases.values()),
        catalog,
        flat_rates,
        log,
    )
    if queue_path == sample_path:
        st.info(_sample_notice(queue))
    elif st.session_state.get("queue_built"):
        st.info(
            "Es gab noch keine Review-Queue. Sie wurde mit der Regelprüfung erstellt; "
            "die Dokumentationsprüfung startet mit: python -m tarifcheck queue --with-claude"
        )
    entries = [entry for entry in queue.entries if entry.case_id in cases]
    queue = Queue(entries=tuple(entries))
    states = log.states()

    options = [CASE_LIST, *(entry.case_id for entry in queue.entries)]
    view = st.sidebar.selectbox("Ansicht", options, key="view")
    st.sidebar.caption(f"Quelle: {SOURCE_LABELS[source_name()]}")
    st.sidebar.caption(f"Queue: {queue_path}")
    st.sidebar.caption(f"Audit-Log: {log.path}")
    if view == CASE_LIST:
        _show_case_list(cases, queue, states)
    else:
        _show_case(cases[view], queue.entry(view), states, log, catalog, flat_rates)


main()
