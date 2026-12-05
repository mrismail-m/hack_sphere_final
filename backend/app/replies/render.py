"""Render checked text and transport controls for a domain reply plan."""

from __future__ import annotations

import logging

from backend.app.channels.base import Button, ListRow, OutgoingMessage
from backend.app.domain.contracts import ReplyPlan
from backend.app.replies.templates import literal, localized, money, render_text
from backend.app.replies.validator import validate_reply
from backend.app.trace.tracer import code_span

log = logging.getLogger(__name__)

_OPTION_COPY = {
    "yes": ("Yes", "Haan", "ہاں"),
    "no": ("No", "Nahi", "نہیں"),
    "edit": ("Edit", "Badlein", "تبدیل کریں"),
    "cancel": ("Cancel", "Cancel", "منسوخ کریں"),
    "skip": ("Skip item", "Item hata dein", "آئٹم ہٹا دیں"),
    "cash": ("Cash", "Cash", "نقد"),
    "reduce": ("Reduce order", "Kam karein", "آرڈر کم کریں"),
    "owner": ("Ask the owner", "Owner se poochein", "دکاندار سے پوچھیں"),
    "undo": ("Undo", "Wapas karein", "واپس کریں"),
    "accept": ("Looks right", "Theek hai", "ٹھیک ہے"),
}


def _titles(plan: ReplyPlan, language: str, limit: int) -> list[str]:
    result = []
    for option in plan.options:
        action = option.id.rsplit(":", 1)[-1]
        if action == "confirm" and plan.template_key == "confirm_summary":
            prefix = "تصدیق" if language == "urdu" else "Confirm"
            text = f"{prefix} {money(plan.facts['total'])}"
            if len(text) > limit:
                text = prefix
        elif action == "cancel" and plan.template_key == "ask_exceeds_stock":
            text = localized(_OPTION_COPY["skip"], language)
        else:
            text = localized(_OPTION_COPY[action], language) if action in _OPTION_COPY else literal(option.label)
        result.append(text[:limit])
    if len({title.casefold() for title in result}) != len(result):
        return [f"{i}. {title}"[:limit] for i, title in enumerate(result, 1)]
    return result


def render(
    plan: ReplyPlan, to_e164: str, language: str, *, trace_id: str | None = None,
) -> OutgoingMessage:
    try:
        text = str(plan.facts["text"])[:4096] if plan.template_key == "echo" else render_text(
            plan.template_key, plan.facts, language,
        )
        # The M0 echo is diagnostic. Only domain templates participate in validation.
        if plan.template_key != "echo":
            errors = validate_reply(plan, text, language)
            if errors and trace_id:
                code_span(trace_id, "reply_validate", None, None, list(errors))
            if errors:
                raise ValueError(", ".join(errors))
        result = OutgoingMessage(to_e164=to_e164, text=text)

        count = len(plan.options)
        if count and any(not option.id or len(option.id) > 200 for option in plan.options):
            raise ValueError("Invalid reply option ID")
        if 0 < count <= 3:
            result.buttons = [
                Button(option.id, title) for option, title in zip(plan.options, _titles(plan, language, 20))
            ]
        elif 4 <= count <= 10:
            result.list_rows = [
                ListRow(option.id, title, literal(option.description, 72) or None)
                for option, title in zip(plan.options, _titles(plan, language, 24))
            ]
            result.list_button = localized(("See options", "Options dekhein", "اختیارات دیکھیں"), language)
        elif count > 10:
            listing = "\n".join(f"{index}. {title}" for index, title in enumerate(_titles(plan, language, 48), 1))
            result.text = f"{text}\n{listing}"

        limit = 1024 if result.buttons or result.list_rows else 4096
        if not result.text.strip() or len(result.text) > limit:
            # A clipped basket could omit an item the customer is being asked to confirm.
            raise ValueError("Reply exceeds the channel text limit")
        if trace_id:
            code_span(trace_id, "reply_validate", None, {"template_key": plan.template_key})
        return result
    except (KeyError, TypeError, ValueError):
        log.warning("Reply validation failed for template %s", plan.template_key)
        return OutgoingMessage(to_e164=to_e164, text=render_text("safe_fallback", {}, language))
