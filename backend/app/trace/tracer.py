"""Persist provider usage and deterministic spans in the shared trace tables."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
import json
from time import perf_counter
from typing import Any
from uuid import uuid4

from pydantic import BaseModel
from sqlmodel import Session, select

from backend.app.db import get_engine
from backend.app.models.system import Span, Trace
from backend.app.safety.redact import redact


def _safe(value: Any) -> Any:
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="json")
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, dict):
        return {redact(str(key)): _safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe(item) for item in value]
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return redact(str(value))


class SpanWriter:
    def __init__(self, row: Span) -> None:
        self.row = row

    def set_input(self, redacted: Any) -> None:
        value = _safe(redacted)
        self.row.input_redacted = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)

    def set_output(self, obj: Any) -> None:
        value = _safe(obj)
        self.row.output_json = value if isinstance(value, (dict, list)) else {"value": value}

    def set_usage(
        self,
        raw_usage: dict[str, Any] | None,
        input_tokens: int | None,
        output_tokens: int | None,
        thinking_tokens: int | None,
        cached_tokens: int | None,
    ) -> None:
        self.row.raw_usage_json = raw_usage
        self.row.input_tokens = input_tokens
        self.row.output_tokens = output_tokens
        self.row.thinking_tokens = thinking_tokens
        self.row.cached_tokens = cached_tokens
        usage = raw_usage or {}
        self.row.total_tokens = usage.get("total_tokens", usage.get("total_token_count"))
        self.row.tokens_reported = any(
            value is not None for value in (
                input_tokens, output_tokens, thinking_tokens, cached_tokens, self.row.total_tokens,
            )
        )

    def add_flags(self, flags: list[str]) -> None:
        self.row.risk_flags = sorted(set(self.row.risk_flags or []) | set(flags))

    def set_error(self, error: str) -> None:
        self.row.status = "error"
        self.row.error = redact(error)

    def save(self) -> None:
        with Session(get_engine()) as session:
            trace = session.get(Trace, self.row.trace_id)
            if trace is None:
                return
            self.row.git_sha = trace.git_sha
            session.add(self.row)
            session.commit()


def new_trace(
    provider_msg_id: str | None, customer_pid: str | None, channel: str, *, git_sha: str | None = None
) -> str:
    trace_id = str(uuid4())
    with Session(get_engine()) as session:
        session.add(Trace(
            trace_id=trace_id, provider_msg_id=redact(provider_msg_id) if provider_msg_id else None,
            customer_pid=customer_pid, channel=channel, git_sha=git_sha,
        ))
        session.commit()
    return trace_id


@asynccontextmanager
async def span(
    trace_id: str, step: str, provider: str = "code", model: str | None = None
) -> AsyncIterator[SpanWriter]:
    writer = SpanWriter(Span(
        span_id=str(uuid4()), trace_id=trace_id, step=step, provider=provider, model_requested=model,
    ))
    started = perf_counter()
    try:
        yield writer
    except BaseException as exc:
        writer.set_error(type(exc).__name__)
        raise
    finally:
        writer.row.ended_at = datetime.now(UTC)
        writer.row.latency_ms = round((perf_counter() - started) * 1000)
        writer.save()


def code_span(
    trace_id: str,
    step: str,
    input: Any,
    output: Any,
    flags: list[str] | None = None,
    latency_ms: int = 0,
) -> None:
    end = datetime.now(UTC)
    writer = SpanWriter(Span(
        span_id=str(uuid4()), trace_id=trace_id, step=step, ended_at=end,
        started_at=end - timedelta(milliseconds=latency_ms), latency_ms=latency_ms,
    ))
    if input is not None:
        writer.set_input(input)
    if output is not None:
        writer.set_output(output)
    writer.add_flags(flags or [])
    writer.save()


def finish_trace(trace_id: str) -> None:
    with Session(get_engine()) as session:
        trace = session.get(Trace, trace_id)
        if trace is None:
            return
        spans = session.exec(select(Span).where(Span.trace_id == trace_id)).all()
        reported_totals = [row.total_tokens for row in spans if row.total_tokens is not None]
        trace.total_tokens = sum(reported_totals) if reported_totals else None
        trace.flags = sorted({flag for row in spans for flag in (row.risk_flags or [])})
        trace.ended_at = datetime.now(UTC)
        trace.latency_ms = round(
            (trace.ended_at - trace.started_at.replace(tzinfo=UTC)).total_seconds() * 1000
        )
        session.add(trace)
        session.commit()
