"""Channel entry point for the first integration milestone."""

from __future__ import annotations

from hashlib import sha256
from typing import TYPE_CHECKING

from backend.app.pipeline.schemas import Extraction
from backend.app.replies.render import render
from backend.app.trace.tracer import new_trace

if TYPE_CHECKING:
    from backend.app.channels.base import IncomingMessage


async def process_message(msg: IncomingMessage) -> None:
    from backend.app.channels import outbound
    from backend.app.domain import engine

    customer_id, _ = engine.resolve_customer(msg.sender_e164, msg.channel)
    context = engine.TurnContext(
        customer_id=customer_id,
        channel=msg.channel,
        trace_id=new_trace(msg.provider_msg_id, customer_id, msg.channel),
        language="roman_urdu",
        now=msg.ts,
        input_type=msg.type,
        raw_text=msg.text,
        raw_text_hash=sha256(msg.text.encode("utf-8")).hexdigest() if msg.text else None,
    )

    if msg.type == "interactive" and msg.interactive_id:
        result = engine.handle_interactive(context, msg.interactive_id)
    elif msg.type == "text" and msg.text:
        extraction = Extraction(
            transcript=None,
            intent="unclear",
            intent_confidence=0,
            lines=[],
            edits=[],
            answer_to_pending=None,
            payment_hint="unknown",
            stated_amount_rs=None,
            language="roman_urdu",
        )
        result = engine.handle_extraction(context, extraction)
        # U1's echo uses the transcript. Text inputs keep their transcript null.
        for plan in result.replies:
            if plan.template_key == "echo":
                plan.facts = {"text": msg.text}
    else:
        return

    for plan in result.replies:
        reply = render(plan, msg.sender_e164, context.language)
        reply.reply_for_msg_id = msg.provider_msg_id
        await outbound.send(reply)
