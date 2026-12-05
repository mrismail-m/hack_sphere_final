"""Reject reply content outside the facts supplied by the domain."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from backend.app.replies.templates import render_text

if TYPE_CHECKING:
    from backend.app.domain.contracts import ReplyPlan

_PRICE = re.compile(r"[+-]?Rs\s+\d[\d,]*(?:\.\d{1,2})?")
_CONFIRMATION = re.compile(
    r"\b(?:order\s+(?:[A-Z]+-[0-9]+\s+)?(?:was\s+|is\s+)?(?:placed|confirmed)|confirm\s+ho\s+gaya)\b|تصدیق ہو گئی",
    re.IGNORECASE,
)
_CONFIRMED_STATES = {"confirmed", "packed", "out_for_delivery", "delivered"}


def validate_reply(
    plan: ReplyPlan, text: str, language: str, *, allowed: tuple[str, ...] = (),
) -> tuple[str, ...]:
    key = plan.template_key
    facts = plan.facts
    expected = str(facts["text"]) if key == "echo" else render_text(key, facts, language)
    failures = []

    if text != expected and text not in allowed:
        if _PRICE.findall(text) != _PRICE.findall(expected):
            failures.append("PRICE_MISMATCH")
        if key in {"confirm_summary", "ask_history_confirm", "v2_diff"}:
            expected_lines = [line for line in expected.splitlines() if line.startswith(("- ", "~", "+ "))]
            actual_lines = [line for line in text.splitlines() if line.startswith(("- ", "~", "+ "))]
            if len(expected_lines) != len(actual_lines):
                failures.append("MISSING_OR_EXTRA_LINES")
            elif actual_lines != expected_lines:
                failures.append("LINE_FACT_MISMATCH")
        # Reject even edits outside price and line fields, including extra variants and claims.
        failures.append("UNSUPPORTED_REPLY_FACTS")
        if key != "order_confirmed" and _CONFIRMATION.search(text) and not _CONFIRMATION.search(expected):
            failures.append("PREMATURE_CONFIRMATION")

    if key == "confirm_summary" and sum(row["line_total"] for row in facts["lines"]) != facts["total"]:
        failures.append("TOTAL_MISMATCH")
    if key == "v2_diff" and facts["total_after"] - facts["total_before"] != facts["delta"]:
        failures.append("TOTAL_MISMATCH")
    state = facts.get("status")
    if key == "order_confirmed" and state is not None and state not in _CONFIRMED_STATES:
        failures.append("PREMATURE_CONFIRMATION")
    if key in {"confirm_summary", "order_confirmed"} and facts.get("remaining_questions"):
        failures.append("PENDING_QUESTION")
    return tuple(failures)
