"""Optionally select alternate copy for a small set of fact-free replies."""

from __future__ import annotations

from dataclasses import replace

from pydantic import BaseModel, ValidationError

from backend.app.channels.base import OutgoingMessage
from backend.app.config import get_settings
from backend.app.domain.contracts import ReplyPlan
from backend.app.llm.gemini_client import GeminiClient
from backend.app.llm.result import ProviderError
from backend.app.replies.templates import localized
from backend.app.replies.validator import validate_reply
from backend.app.trace.tracer import span

_ALTERNATIVES = {
    "sorry_retry": ("Please send your order again.", "Meherbani karke order dobara bhej dein.",
                    "براہ کرم اپنا آرڈر دوبارہ بھیج دیں۔"),
    "voice_unclear": ("Please type out your order.", "Meherbani karke order type kar dein.",
                      "براہ کرم اپنا آرڈر لکھ کر بھیج دیں۔"),
    "photo_unclear": ("Please type the items in the photo.", "Meherbani karke photo ke items likh dein.",
                      "براہ کرم تصویر میں موجود اشیا لکھ دیں۔"),
}


class Choice(BaseModel):
    use_alternative: bool


async def phrase(plan: ReplyPlan, reply: OutgoingMessage, language: str, trace_id: str) -> OutgoingMessage:
    settings = get_settings()
    choices = _ALTERNATIVES.get(plan.template_key)
    if not (settings.phrasing_enabled and settings.gemini_api_key and choices):
        return reply
    alternate = localized(choices, language)
    client = GeminiClient(settings.gemini_api_key, min(settings.llm_timeout_s, 2))
    model = settings.gemini_text_model or "gemini-3.5-flash-lite"
    try:
        for _ in range(min(settings.reply_validator_laps, 3)):
            async with span(trace_id, "reply_phrase", "gemini", model) as event:
                try:
                    proposed = await client.generate(
                        model, "Choose the clearest of two approved replies. Return only the choice.",
                        f"Original: {reply.text}\nAlternative: {alternate}", Choice.model_json_schema(),
                    )
                    event.set_usage(proposed.usage, proposed.input_tokens, proposed.output_tokens,
                                    proposed.thinking_tokens, proposed.cached_tokens)
                    choice = Choice.model_validate_json(proposed.text)
                    text = alternate if choice.use_alternative else reply.text
                    failures = validate_reply(plan, text, language, allowed=(alternate,))
                    if not failures:
                        return replace(reply, text=text)
                    event.add_flags(list(failures))
                except (ProviderError, ValidationError):
                    event.set_error("Phrasing selection failed")
        return reply
    finally:
        await client.close()
