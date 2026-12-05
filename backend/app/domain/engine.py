"""Domain engine contract (agents.md §4.3): the only entry points the pipeline, channels and owner API call.

handle_extraction / handle_interactive are real (U6). Owner actions are stubs until U9; signatures are frozen.
"""
from __future__ import annotations

import hashlib
import hmac
from typing import TYPE_CHECKING

from sqlmodel import Session

from backend.app.config import get_settings
from backend.app.db import get_engine, immediate_session
from backend.app.domain import matching
from backend.app.domain.contracts import DomainEvent, DomainResult, Option, ReplyPlan, TurnContext  # noqa: F401
from backend.app.domain.flow import Turn
from backend.app.importer.schemas import mask_phone
from backend.app.models import Customer

if TYPE_CHECKING:
    from backend.app.pipeline.schemas import Extraction


def _echo(text: str) -> DomainResult:
    return DomainResult(replies=[ReplyPlan("echo", {"text": text})], events=[], flags=[])


def customer_pid(sender_e164: str) -> str:
    """Pseudonymous id: "C-" + HMAC-SHA256(PHONE_PEPPER, e164)[:10] (arch §3)."""
    pepper = get_settings().phone_pepper.encode()
    return "C-" + hmac.new(pepper, sender_e164.encode(), hashlib.sha256).hexdigest()[:10]


def resolve_customer(sender_e164: str, channel: str) -> tuple[str, bool]:
    """(customer_id, is_new). Unknown numbers get a row with credit limit 0 and the stricter type (D-017)."""
    pid = customer_pid(sender_e164)
    with immediate_session() as s:
        if s.get(Customer, pid) is not None:
            return pid, False
        s.add(Customer(id=pid, phone_e164=sender_e164, phone_masked=mask_phone(sender_e164),
                       customer_type="household", credit_limit_paisa=0, default_payment="credit"))
    return pid, True


def _run(ctx: TurnContext, fn) -> DomainResult:
    with immediate_session() as s:
        turn = Turn(s, ctx)
        if turn.customer is None:
            return DomainResult([ReplyPlan("sorry_retry", {})], [], ["UNKNOWN_CUSTOMER"])
        fn(turn)
        return turn.result()


def handle_extraction(ctx: TurnContext, ex: Extraction) -> DomainResult:
    return _run(ctx, lambda t: t.run_extraction(ex))


def handle_interactive(ctx: TurnContext, interactive_id: str) -> DomainResult:
    return _run(ctx, lambda t: t.run_interactive(interactive_id))


# owner actions (called by owner/api.py)
def owner_approve(decision_id: int, actor: str) -> DomainResult:
    return _echo(f"approved {decision_id}")


def owner_correct(decision_id: int, correction: dict, actor: str) -> DomainResult:
    return _echo(f"corrected {decision_id}")


def owner_reject(decision_id: int, actor: str, reason: str | None) -> DomainResult:
    return _echo(f"rejected {decision_id}")


def set_order_status(order_id: str, status: str, actor: str) -> DomainResult:
    return _echo(f"{order_id} -> {status}")


def candidate_names(text: str, customer_id: str, k: int = 10) -> list[str]:
    """For the LLM prompt: names only, never prices."""
    with Session(get_engine()) as s:
        return matching.candidate_names(s, text, customer_id, k)


def vocabulary_terms() -> list[str]:
    """Catalog aliases + brand names + unit words, for the Whisper prompt."""
    with Session(get_engine()) as s:
        return matching.vocabulary_terms(s)
