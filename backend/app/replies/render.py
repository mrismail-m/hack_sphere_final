"""Starter replies shared by the domain and transport milestones."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from backend.app.channels.base import OutgoingMessage
    from backend.app.domain.engine import ReplyPlan


def render(plan: ReplyPlan, to_e164: str, language: str) -> OutgoingMessage:
    from backend.app.channels.base import OutgoingMessage

    if plan.template_key == "echo":
        text = plan.facts["text"]
    elif plan.template_key == "greeting_consent":
        shop = plan.facts["shop_name"]
        text = f"This is the automated ordering assistant for {shop}."
    elif plan.template_key == "sorry_retry":
        text = "Could you send your order again?"
    else:
        text = "I couldn't display the order details. Please contact the shop."
    return OutgoingMessage(to_e164=to_e164, text=text[:4096])
