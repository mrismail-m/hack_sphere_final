"""Channel entry point for text, interactive replies and graceful degradation."""

from __future__ import annotations

import asyncio
from functools import lru_cache
from hashlib import sha256
import logging
from typing import TYPE_CHECKING

from sqlmodel import Session, select

from backend.app.config import get_settings, thresholds
from backend.app.db import get_engine
from backend.app.llm.gemini_client import GeminiClient
from backend.app.llm.groq_client import GroqClient
from backend.app.llm.router import ExtractionUnavailable, TextRouter
from backend.app.models.customers import Alias, ConversationState, Customer, PendingQuestion
from backend.app.models.system import Message
from backend.app.pipeline.extract import TextExtraction, extract_text
from backend.app.pipeline.ingest import claim_message, finish_message
from backend.app.pipeline.langdetect import detect_language
from backend.app.pipeline.media import prepare_media
from backend.app.pipeline.ocr import extract_photo
from backend.app.pipeline.stt import extract_voice
from backend.app.replies.phrasing import phrase
from backend.app.replies.render import render
from backend.app.safety.ratelimit import RateLimiter
from backend.app.safety.redact import redact
from backend.app.trace import tracer

if TYPE_CHECKING:
    from backend.app.channels.base import IncomingMessage

log = logging.getLogger(__name__)
_locks: dict[str, asyncio.Lock] = {}


@lru_cache(maxsize=1)
def _router() -> TextRouter:
    settings = get_settings()
    timeout = settings.llm_timeout_s
    groq = settings.groq_api_key and GroqClient(settings.groq_api_key, timeout)
    gemini = settings.gemini_api_key and GeminiClient(
        settings.gemini_api_key, timeout, settings.llm_temperature,
    )
    return TextRouter(
        groq or None, gemini or None,
        groq_primary=settings.groq_extract_model or "openai/gpt-oss-20b",
        groq_fallback=settings.groq_extract_fallback_model or "openai/gpt-oss-120b",
        gemini_model=settings.gemini_text_model or "gemini-3.5-flash-lite",
        timeout=timeout,
        cache_size=128 if settings.extraction_cache else 0,
    )


@lru_cache(maxsize=1)
def _rate_limiter() -> RateLimiter:
    return RateLimiter(thresholds()["rate_limit"]["msgs_per_min"], 60)


def _record_inbound(msg: IncomingMessage, customer_id: str) -> tuple[list[str], list[str], str | None]:
    with Session(get_engine()) as session:
        customer = session.get(Customer, customer_id)
        preferred_language = customer.lang_pref if customer else None
        private_values = [msg.sender_e164]
        if customer is not None and customer.name:
            private_values.append(customer.name)
        count = get_settings().context_turns
        previous = session.exec(
            select(Message.text_redacted).where(
                Message.customer_id == customer_id,
                Message.direction == "in",
                Message.text_redacted.is_not(None),
            ).order_by(Message.id.desc()).limit(count)
        ).all()
        session.add(Message(
            customer_id=customer_id,
            channel=msg.channel,
            direction="in",
            type=msg.type,
            text_redacted=redact(msg.text, private_values) if msg.text else None,
            provider_msg_id=redact(msg.provider_msg_id),
        ))
        session.commit()
    return [turn for turn in reversed(previous) if turn is not None], private_values, preferred_language


def _remember_language(customer_id: str, language: str) -> None:
    with Session(get_engine()) as session:
        customer = session.get(Customer, customer_id)
        if customer is not None and customer.lang_pref != language:
            customer.lang_pref = language
            session.add(customer)
            session.commit()


def _record_transcript(msg: IncomingMessage, transcript: str) -> None:
    with Session(get_engine()) as session:
        inbound = session.exec(select(Message).where(
            Message.channel == msg.channel, Message.direction == "in",
            Message.provider_msg_id == redact(msg.provider_msg_id),
        )).first()
        if inbound is not None:
            inbound.text_redacted = transcript
            session.add(inbound)
            session.commit()


def _safe_intent(parsed: TextExtraction):
    if "INJECTION_SUSPECT" not in parsed.flags:
        return parsed.extraction
    return parsed.extraction.model_copy(update={
        "intent": "request_human", "lines": [], "edits": [],
        "answer_to_pending": None, "payment_hint": "unknown", "stated_amount_rs": None,
    })


def _conversation(customer_id: str) -> tuple[str | None, str | None, list[str]]:
    with Session(get_engine()) as session:
        state = session.get(ConversationState, customer_id)
        active = session.exec(
            select(PendingQuestion).where(
                PendingQuestion.customer_id == customer_id, PendingQuestion.status == "asked"
            ).order_by(PendingQuestion.id.desc()).limit(1)
        ).first()
        aliases = session.exec(
            select(Alias.alias_norm).where(Alias.customer_id == customer_id, Alias.source == "owner")
            .order_by(Alias.hits.desc()).limit(10)
        ).all()
        return state.state if state else None, active.question_key if active else None, list(aliases)


async def _attach_sim_invoice(msg: IncomingMessage, context, order: tuple[str, int]) -> None:
    from backend.app.channels import outbound
    from backend.app.channels.base import OutgoingMessage
    from backend.app.outputs.invoice import render_invoice

    lang = "ur" if context.language == "urdu" else "en"
    async with tracer.span(context.trace_id, "invoice_render") as step:
        try:
            file = await render_invoice(order[0], order[1], lang)
            response = await outbound.send(OutgoingMessage(
                to_e164=msg.sender_e164, text="رسید" if lang == "ur" else "Invoice",
                document=file.read_bytes(), filename=file.name, reply_for_msg_id=msg.provider_msg_id,
            ))
            if not response.ok:
                step.set_error(response.error_code or "Invoice send failed")
        except Exception as exc:
            step.set_error(type(exc).__name__)


async def process_message(msg: IncomingMessage) -> None:
    from backend.app.channels import outbound
    from backend.app.domain import engine
    from backend.app.main import git_sha

    pid = engine.customer_pid(msg.sender_e164)
    trace_id = tracer.new_trace(msg.provider_msg_id, pid, msg.channel, git_sha=git_sha())
    claimed = False
    status = "failed"
    try:
        text_hash = sha256(msg.text.encode("utf-8")).hexdigest() if msg.text is not None else None
        media_hash = sha256(msg.media_bytes).hexdigest() if msg.media_bytes else None
        claimed = claim_message(msg.channel, msg.provider_msg_id, pid, msg.type, text_hash, media_hash)
        tracer.code_span(trace_id, "dedupe", None, None, [] if claimed else ["TRANSPORT_DUPLICATE"])
        if not claimed:
            return

        lock = _locks.setdefault(pid, asyncio.Lock())
        async with lock:
            customer_id, _ = engine.resolve_customer(msg.sender_e164, msg.channel)
            recent_turns, private_values, preferred_language = _record_inbound(msg, customer_id)
            language = (detect_language(msg.text).primary_language if msg.text else
                        preferred_language or "roman_urdu")
            context = engine.TurnContext(
                customer_id=customer_id, channel=msg.channel, trace_id=trace_id,
                language=language, now=msg.ts, input_type=msg.type,
                raw_text=msg.text, raw_text_hash=text_hash, media_sha256=media_hash,
            )
            if not _rate_limiter().allow(pid):
                tracer.code_span(trace_id, "rate_limit", None, None, ["RATE_LIMITED"])
                result = engine.DomainResult([engine.ReplyPlan("rate_limited", {})], [], [])
            elif msg.type == "interactive" and msg.interactive_id:
                result = engine.handle_interactive(context, msg.interactive_id)
            elif msg.type == "text" and msg.text:
                try:
                    text = redact(msg.text, private_values)
                    state, pending, aliases = _conversation(customer_id)
                    parsed = await extract_text(
                        _router(), trace_id, msg.text, recent_turns=recent_turns,
                        candidate_names=engine.candidate_names(text, customer_id),
                        private_values=private_values, state=state, pending_question=pending, aliases=aliases,
                    )
                except ExtractionUnavailable:
                    result = engine.DomainResult([engine.ReplyPlan("sorry_retry", {})], [], [])
                else:
                    context.language = parsed.detection.primary_language
                    if preferred_language != context.language:
                        _remember_language(customer_id, context.language)
                    result = engine.handle_extraction(context, _safe_intent(parsed))
                    for plan in result.replies:
                        if plan.template_key == "echo":
                            plan.facts = {"text": text}
            elif msg.type == "audio":
                try:
                    audio, mime = prepare_media(msg.media_bytes, msg.media_mime)
                except ValueError:
                    tracer.code_span(trace_id, "media_validation", None, None, ["MEDIA_REJECTED"])
                    result = engine.DomainResult([engine.ReplyPlan("media_rejected", {})], [], [])
                else:
                    voice = await extract_voice(
                        _router(), trace_id, audio, mime, terms=engine.vocabulary_terms(),
                        private_values=private_values, recent_turns=recent_turns,
                    )
                    if voice is None:
                        result = engine.DomainResult([engine.ReplyPlan("voice_unclear", {})], [], [])
                    else:
                        parsed = voice.parsed
                        context.language = parsed.detection.primary_language
                        context.raw_text = parsed.redacted_text
                        context.stt_confidence = voice.confidence
                        _remember_language(customer_id, context.language)
                        _record_transcript(msg, parsed.redacted_text)
                        result = engine.handle_extraction(context, _safe_intent(parsed))
            elif msg.type == "image":
                try:
                    photo, mime = prepare_media(msg.media_bytes, msg.media_mime)
                except ValueError:
                    tracer.code_span(trace_id, "media_validation", None, None, ["MEDIA_REJECTED"])
                    result = engine.DomainResult([engine.ReplyPlan("media_rejected", {})], [], [])
                else:
                    parsed = await extract_photo(trace_id, photo, mime, private_values=private_values)
                    if parsed is None:
                        result = engine.DomainResult([engine.ReplyPlan("photo_unclear", {})], [], [])
                    else:
                        context.language = parsed.detection.primary_language
                        context.raw_text = parsed.redacted_text
                        _remember_language(customer_id, context.language)
                        _record_transcript(msg, parsed.redacted_text)
                        result = engine.handle_extraction(context, _safe_intent(parsed))
            else:
                result = engine.DomainResult([engine.ReplyPlan("media_rejected", {})], [], [])

            tracer.code_span(trace_id, "domain_result", None, None, result.flags)
            status = "processed"
            for plan in result.replies:
                reply = render(plan, msg.sender_e164, context.language, trace_id=trace_id)
                reply = await phrase(plan, reply, context.language, trace_id)
                reply.reply_for_msg_id = msg.provider_msg_id
                async with tracer.span(trace_id, "send_reply") as send_span:
                    sent = await outbound.send(reply)
                    if not sent.ok:
                        send_span.set_error(sent.error_code or "Outbound send failed")
                        status = "send_failed"
                if sent.ok and plan.attach_invoice and msg.channel == "sim":
                    await _attach_sim_invoice(msg, context, plan.attach_invoice)
            if result.events:
                from backend.app.events.sse import publish

                for event in result.events:
                    publish(event)
    except Exception as exc:
        status = "failed"
        log.warning("Message processing failed (%s)", type(exc).__name__)
        tracer.code_span(trace_id, "processing_error", None, {"kind": type(exc).__name__})
    finally:
        if claimed:
            finish_message(msg.channel, msg.provider_msg_id, status)
        tracer.finish_trace(trace_id)
