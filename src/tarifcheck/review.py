"""Review queue and audit log (INT-04). No web framework in here; ``app/review.py`` is the UI.

The queue holds the findings of a check run, one entry per case. The audit log is
append-only: one line when a finding enters the queue, one line per human decision.
Nothing here writes to cases, gold labels or billing.
"""

import hashlib
import json
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from tarifcheck.cases import DEFAULT_CASES_DIR, Case
from tarifcheck.catalog import DEFAULT_DATA_DIR, Catalog, FlatRateCatalog
from tarifcheck.claude_checker import CheckerError, CheckResult
from tarifcheck.findings import DOC_FINDING_TYPES, Finding
from tarifcheck.rules import check_case
from tarifcheck.sources import case_source, check_tariff_version

DEFAULT_QUEUE_PATH = Path("review/queue.json")
DEFAULT_AUDIT_PATH = Path("audit/audit.jsonl")
# Committed queue of all repository cases, shown by the app until a local queue exists
# (decision D-34). Refresh it with `queue --with-claude --queue data/review/sample_queue.json`.
SAMPLE_QUEUE_PATH = Path("data/review/sample_queue.json")
REVIEWER = "demo"  # no login in the demo (intents/INT-04.md, non-goals)
FINDING_ID_LENGTH = 12

EVENT_QUEUED = "finding_queued"
EVENT_DECISION = "decision"
CONFIRMED = "confirmed"
REJECTED = "rejected"
COMMENT = "comment"

type DocChecker = Callable[[Case], CheckResult]
type Clock = Callable[[], datetime]


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class DocCheck(_Model):
    """What produced the documentation findings of a queue entry."""

    model: str
    prompt_version: str


class QueueEntry(_Model):
    case_id: str
    findings: tuple[Finding, ...]
    catalog_version: str  # the rule check always runs
    doc_check: DocCheck | None = None  # None: the documentation check did not run
    doc_check_error: str | None = None  # it ran and gave no usable answer (decision D-21)
    dropped: dict[str, int] = {}  # findings dropped by the guardrails, by reason
    checked_at: str

    @property
    def rule_findings(self) -> tuple[Finding, ...]:
        return tuple(f for f in self.findings if f.type not in DOC_FINDING_TYPES)

    @property
    def doc_findings(self) -> tuple[Finding, ...]:
        return tuple(f for f in self.findings if f.type in DOC_FINDING_TYPES)

    @property
    def doc_check_ran(self) -> bool:
        return self.doc_check is not None and self.doc_check_error is None


class Queue(_Model):
    entries: tuple[QueueEntry, ...]

    def entry(self, case_id: str) -> QueueEntry | None:
        return next((entry for entry in self.entries if entry.case_id == case_id), None)


def finding_id(finding: Finding) -> str:
    """Identifies exactly this finding: any change of its content gives another ID."""
    canonical = json.dumps(finding.model_dump(mode="json"), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:FINDING_ID_LENGTH]


def _timestamp(clock: Clock | None) -> str:
    now = clock() if clock else datetime.now(UTC)
    return now.isoformat(timespec="seconds")


def load_review_cases(
    directory: Path = DEFAULT_CASES_DIR,
    *,
    data_dir: Path = DEFAULT_DATA_DIR,
    catalog_version: str | None = None,
) -> list[Case]:
    """The cases to review, from the source chosen by ``TARIFCHECK_SOURCE``.

    With ``catalog_version``, a source that states another tariff version is refused.
    """
    source = case_source(directory, data_dir)
    cases = source.load_all()
    if catalog_version is not None:
        check_tariff_version(source, catalog_version)
    return cases


def build_queue(
    cases: Iterable[Case],
    catalog: Catalog,
    flat_rates: FlatRateCatalog | None = None,
    *,
    doc_checker: DocChecker | None = None,
    doc_check: DocCheck | None = None,
    clock: Clock | None = None,
) -> Queue:
    """Check every case. Rules always; the documentation check when a checker is given.

    A case the model did not answer usably is marked with the error. It never looks
    like a case without findings.
    """
    if (doc_checker is None) != (doc_check is None):
        raise ValueError("doc_checker and doc_check belong together")
    entries = []
    for case in cases:
        findings = check_case(case, catalog, flat_rates)
        error, dropped = None, Counter()
        if doc_checker is not None:
            try:
                result = doc_checker(case)
            except CheckerError as failure:
                error = str(failure)
            else:
                findings = [*findings, *result.findings]
                dropped = result.drops
        entries.append(
            QueueEntry(
                case_id=case.id,
                findings=tuple(findings),
                catalog_version=catalog.meta.technical_version,
                doc_check=doc_check,
                doc_check_error=error,
                dropped=dict(dropped),
                checked_at=_timestamp(clock),
            )
        )
    return Queue(entries=tuple(entries))


def save_queue(queue: Queue, path: Path = DEFAULT_QUEUE_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(queue.model_dump_json(indent=1), encoding="utf-8")


def load_queue(path: Path = DEFAULT_QUEUE_PATH) -> Queue:
    return Queue.model_validate_json(path.read_text(encoding="utf-8"))


# --- audit log --------------------------------------------------------------------------


class AuditEvent(_Model):
    event: Literal["finding_queued", "decision"]
    at: str
    finding_id: str
    case_id: str
    finding: Finding | None = None  # finding_queued: the finding as it was shown
    decision: Literal["confirmed", "rejected", "comment"] | None = None
    comment: str | None = None
    reviewer: str | None = None


@dataclass(frozen=True)
class ReviewState:
    """Where a finding stands: the latest decision and every comment so far."""

    decision: str | None = None  # confirmed, rejected, or None while open
    decided_at: str | None = None
    comments: tuple[str, ...] = field(default=())

    @property
    def open(self) -> bool:
        return self.decision is None


class AuditLog:
    """Append-only JSON lines. A line is never changed or removed."""

    def __init__(self, path: Path = DEFAULT_AUDIT_PATH, *, clock: Clock | None = None):
        self.path = path
        self._clock = clock

    def events(self) -> list[AuditEvent]:
        if not self.path.is_file():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()
        return [AuditEvent.model_validate_json(line) for line in lines if line.strip()]

    def _append(self, events: Iterable[AuditEvent]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as log:
            for event in events:
                log.write(event.model_dump_json(exclude_none=True) + "\n")

    def record_queue(self, queue: Queue) -> int:
        """Log every finding that is not in the log yet. Returns how many were added."""
        known = {event.finding_id for event in self.events() if event.event == EVENT_QUEUED}
        new = []
        for entry in queue.entries:
            for finding in entry.findings:
                identifier = finding_id(finding)
                if identifier in known:
                    continue
                known.add(identifier)
                new.append(
                    AuditEvent(
                        event=EVENT_QUEUED,
                        at=_timestamp(self._clock),
                        finding_id=identifier,
                        case_id=finding.case_id,
                        finding=finding,
                    )
                )
        self._append(new)
        return len(new)

    def record_decision(self, finding: Finding, decision: str, comment: str | None = None) -> None:
        """A human decision on a finding: confirmed, rejected, or a comment on its own."""
        if decision not in (CONFIRMED, REJECTED, COMMENT):
            raise ValueError(f"Unknown decision {decision!r}")
        comment = (comment or "").strip() or None
        if decision == COMMENT and comment is None:
            raise ValueError("A comment needs text")
        event = AuditEvent(
            event=EVENT_DECISION,
            at=_timestamp(self._clock),
            finding_id=finding_id(finding),
            case_id=finding.case_id,
            decision=decision,
            comment=comment,
            reviewer=REVIEWER,
        )
        self._append([event])

    def states(self) -> dict[str, ReviewState]:
        """The current state per finding ID, replayed from the log."""
        states: dict[str, ReviewState] = {}
        for event in self.events():
            if event.event != EVENT_DECISION:
                continue
            state = states.get(event.finding_id, ReviewState())
            comments = (*state.comments, event.comment) if event.comment else state.comments
            if event.decision == COMMENT:
                state = ReviewState(state.decision, state.decided_at, comments)
            else:
                state = ReviewState(event.decision, event.at, comments)
            states[event.finding_id] = state
        return states


# --- highlighting -----------------------------------------------------------------------


@dataclass(frozen=True)
class Segment:
    """A piece of the documentation and the findings whose quote covers it."""

    text: str
    finding_ids: tuple[str, ...] = ()


def _squash_with_offsets(text: str) -> tuple[str, list[int]]:
    """Whitespace runs become one space (as decision D-19 does); offsets map back."""
    squashed: list[str] = []
    offsets: list[int] = []
    pending_space = False
    for index, char in enumerate(text):
        if char.isspace():
            pending_space = bool(squashed)
            continue
        if pending_space:
            squashed.append(" ")
            offsets.append(index - 1)
            pending_space = False
        squashed.append(char)
        offsets.append(index)
    return "".join(squashed), offsets


def highlight(documentation: str, findings: Iterable[Finding]) -> list[Segment]:
    """Split the documentation into segments, marking where the quotes of findings are.

    Quotes are stored with normalised whitespace, so they are matched against the
    normalised text and mapped back to the original. A quote that is not found marks
    nothing. Joining the segment texts always gives the documentation back.
    """
    squashed, offsets = _squash_with_offsets(documentation)
    covering: list[list[str]] = [[] for _ in documentation]
    for finding in findings:
        quote = " ".join((finding.quote or "").split())
        start = squashed.find(quote) if quote else -1
        if start < 0:
            continue
        first, last = offsets[start], offsets[start + len(quote) - 1]
        identifier = finding_id(finding)
        for position in range(first, last + 1):
            if identifier not in covering[position]:
                covering[position].append(identifier)
    segments: list[Segment] = []
    start = 0
    for position in range(1, len(documentation) + 1):
        if position == len(documentation) or covering[position] != covering[start]:
            segments.append(Segment(documentation[start:position], tuple(covering[start])))
            start = position
    return segments


# --- summary for the case list ----------------------------------------------------------


@dataclass(frozen=True)
class EntrySummary:
    rule_findings: int
    doc_findings: int | None  # None: the documentation check did not run or failed
    open: int
    decided: int


def summarize(entry: QueueEntry, states: dict[str, ReviewState]) -> EntrySummary:
    decided = sum(
        1 for finding in entry.findings if not states.get(finding_id(finding), ReviewState()).open
    )
    return EntrySummary(
        rule_findings=len(entry.rule_findings),
        doc_findings=len(entry.doc_findings) if entry.doc_check_ran else None,
        open=len(entry.findings) - decided,
        decided=decided,
    )
