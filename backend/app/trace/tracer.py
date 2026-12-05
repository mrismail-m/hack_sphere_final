"""Trace interfaces shared by the pipeline and domain at milestone M0."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4


class _NoOpSpan:
    def set_input(self, redacted: Any) -> None:
        pass

    def set_output(self, obj: Any) -> None:
        pass

    def set_usage(
        self,
        raw_usage: Any,
        input_tokens: int | None,
        output_tokens: int | None,
        thinking_tokens: int | None,
        cached_tokens: int | None,
    ) -> None:
        pass

    def add_flags(self, flags: list[str]) -> None:
        pass

    def set_error(self, error: str) -> None:
        pass


def new_trace(provider_msg_id: str | None, customer_pid: str | None, channel: str) -> str:
    return str(uuid4())


@asynccontextmanager
async def span(
    trace_id: str, step: str, provider: str = "code", model: str | None = None
) -> AsyncIterator[_NoOpSpan]:
    yield _NoOpSpan()


def code_span(
    trace_id: str,
    step: str,
    input: Any,
    output: Any,
    flags: list[str] | None = None,
    latency_ms: int = 0,
) -> None:
    pass
