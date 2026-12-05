"""One-question-at-a-time queue (arch §10, FR-0.1). Issues are stored as pending_questions; only the head is
ever sent. Reply ids are `q{id}:{option_key}` so a tap binds to exactly one question.
"""
from dataclasses import dataclass, field
from typing import Any

from sqlmodel import Session, select

from backend.app.models import PendingQuestion
from backend.app.models.common import utcnow

# Lower number = asked first (arch §10 priority list).
PRIORITY = {
    "duplicate": 2,
    "qty_sanity": 3,
    "unit_conflict": 4,
    "unit_ambiguous": 4,
    "item_choice": 5,
    "did_you_mean": 5,
    "history_confirm": 6,
    "substitute": 7,
    "exceeds_stock": 7,
    "quantity": 8,
    "low_confidence": 8,
    "credit_limit": 9,
    "what_change": 9,
    "confirm": 10,
}
ACTIVE = ("open", "asked")


@dataclass
class Opt:
    key: str
    label: str            # button/list title: <= 20 chars for buttons, <= 24 for list rows
    description: str | None = None


@dataclass
class Issue:
    kind: str             # PRIORITY key
    template_key: str     # ReplyPlan key from the tasks.md registry
    facts: dict[str, Any]
    options: list[Opt] = field(default_factory=list)
    context: dict[str, Any] = field(default_factory=dict)  # what the answer handler needs
    line_ref: int | None = None
    affects_price: bool = True


def enqueue(session: Session, customer_id: str, order_id: str | None, issue: Issue) -> PendingQuestion:
    ui = "text" if not issue.options else ("buttons" if len(issue.options) <= 3 else "list")
    q = PendingQuestion(
        customer_id=customer_id, order_id=order_id, kind=issue.kind, line_ref=issue.line_ref,
        question_key=issue.template_key, priority=PRIORITY.get(issue.kind, 50), affects_price=issue.affects_price,
        ui=ui, options_json={"facts": issue.facts, "context": issue.context,
                             "options": [o.__dict__ for o in issue.options]})
    session.add(q)
    session.flush()
    return q


def active(session: Session, customer_id: str) -> list[PendingQuestion]:
    return list(session.exec(
        select(PendingQuestion).where(PendingQuestion.customer_id == customer_id, PendingQuestion.status.in_(ACTIVE))
        .order_by(PendingQuestion.priority, PendingQuestion.id)
    ).all())


def head(session: Session, customer_id: str) -> PendingQuestion | None:
    qs = active(session, customer_id)
    return qs[0] if qs else None


def asked(session: Session, customer_id: str) -> PendingQuestion | None:
    """The question the customer is currently looking at."""
    return next((q for q in active(session, customer_id) if q.status == "asked"), None)


def mark_asked(session: Session, q: PendingQuestion) -> None:
    # Only one question is "asked" at a time; an earlier one goes back to the queue.
    for other in active(session, q.customer_id):
        if other.id != q.id and other.status == "asked":
            other.status = "open"
            session.add(other)
    q.status = "asked"
    q.asked_at = utcnow()
    session.add(q)


def close(session: Session, q: PendingQuestion, status: str = "answered") -> None:
    q.status = status
    q.answered_at = utcnow()
    session.add(q)


def supersede(session: Session, customer_id: str, kinds: tuple[str, ...] | None = None) -> None:
    for q in active(session, customer_id):
        if kinds is None or q.kind in kinds:
            close(session, q, "superseded")


def option_id(q: PendingQuestion, key: str) -> str:
    return f"q{q.id}:{key}"


def parse_option_id(interactive_id: str) -> tuple[int, str] | None:
    if not interactive_id.startswith("q") or ":" not in interactive_id:
        return None
    qid, _, key = interactive_id[1:].partition(":")
    return (int(qid), key) if qid.isdigit() and key else None


def option_by_index(q: PendingQuestion, index: int) -> str | None:
    """"2nd wala" -> the key of option 2 (1-based)."""
    opts = (q.options_json or {}).get("options") or []
    return opts[index - 1]["key"] if 1 <= index <= len(opts) else None


def option_keys(q: PendingQuestion) -> list[str]:
    return [o["key"] for o in (q.options_json or {}).get("options") or []]
