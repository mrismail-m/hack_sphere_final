"""Domain contract types (agents.md §4.3). Re-exported by engine.py; import them from there."""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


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
    raw_text: str | None = None  # D-031: customer's text / transcript, for the confirmation gate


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
