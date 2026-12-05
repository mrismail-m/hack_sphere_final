"""Domain engine contract (agents.md §4.3).

U1 stub: every entry point returns a fixed `echo` plan so the pipeline and UI can be built end to end.
The real engine replaces these bodies in U6-U9; the signatures stay frozen.
"""
from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlmodel import Session

from backend.app.config import get_settings
from backend.app.db import get_engine
from backend.app.domain import matching
from backend.app.models import Customer

if TYPE_CHECKING:
    from backend.app.pipeline.schemas import Extraction


@dataclass
class TurnContext:
    customer_id: str          # pseudonymous "C-xxxx"
    channel: str
    trace_id: str
    language: str             # "roman_urdu" | "urdu" | "english" | "mixed"
    now: datetime
    input_type: str           # "text" | "audio" | "image" | "interactive"
    raw_text_hash: str | None = None
    media_sha256: str | None = None
    stt_confidence: float | None = None


@dataclass
class Option:
    id: str                   # "q{pending_question_id}:{option_key}"
    label: str                # button title / list row title
    description: str | None = None


@dataclass
class ReplyPlan:
    template_key: str         # e.g. "ask_substitute", "confirm_summary", "v2_diff", "holding_owner"
    facts: dict[str, Any]     # every number/name the template may print, computed by code
    options: list[Option] = field(default_factory=list)
    attach_invoice: tuple[str, int] | None = None   # (order_id, version)


@dataclass
class DomainEvent:
    type: str                 # "order_updated", "decision_created", "stock_changed", "low_stock", ...
    payload: dict[str, Any]


@dataclass
class DomainResult:
    replies: list[ReplyPlan]
    events: list[DomainEvent]
    flags: list[str]          # risk flag names for the trace


def _echo(text: str) -> DomainResult:
    return DomainResult(replies=[ReplyPlan("echo", {"text": text})], events=[], flags=[])


def customer_pid(sender_e164: str) -> str:
    """Pseudonymous id: "C-" + HMAC-SHA256(PHONE_PEPPER, e164)[:10] (arch §3)."""
    pepper = get_settings().phone_pepper.encode()
    return "C-" + hmac.new(pepper, sender_e164.encode(), hashlib.sha256).hexdigest()[:10]


def resolve_customer(sender_e164: str, channel: str) -> tuple[str, bool]:
    """(customer_id, is_new). Stub: looks the number up but does not create a row yet (U6)."""
    with Session(get_engine()) as s:
        row = s.get(Customer, customer_pid(sender_e164))
    return customer_pid(sender_e164), row is None


def handle_extraction(ctx: TurnContext, ex: Extraction) -> DomainResult:
    return _echo(getattr(ex, "transcript", "") or "")


def handle_interactive(ctx: TurnContext, interactive_id: str) -> DomainResult:
    return _echo(interactive_id)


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
