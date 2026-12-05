"""Bounded extraction fallback with per-provider circuit breakers."""

import asyncio
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
import json
from time import monotonic
from typing import Any, Protocol

from pydantic import ValidationError

from backend.app.llm.result import ModelReply, ProviderError, duration_seconds
from backend.app.pipeline.schemas import Extraction
from backend.app.trace import tracer


class TextClient(Protocol):
    async def generate(
        self, model: str, instructions: str, prompt: str, schema: dict[str, Any]
    ) -> ModelReply: ...


@dataclass
class _Circuit:
    until: float = 0.0
    failures: int = 0


class ExtractionUnavailable(Exception):
    """All applicable extraction attempts failed or were skipped."""


class TextRouter:
    def __init__(
        self,
        groq: TextClient | None,
        gemini: TextClient | None,
        *,
        groq_primary: str,
        groq_fallback: str,
        gemini_model: str,
        timeout: float = 5,
        cache_size: int = 128,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        self.routes = [
            ("groq", groq_primary, groq),
            ("groq", groq_fallback, groq),
            ("gemini", gemini_model, gemini),
        ]
        self.timeout = timeout
        self.cache_size = cache_size
        self.clock = clock
        self.circuits = {"groq": _Circuit(), "gemini": _Circuit()}
        self.model_cooldowns: dict[tuple[str, str], float] = {}
        self.cache: OrderedDict[bytes, str] = OrderedDict()

    async def extract(
        self,
        trace_id: str,
        instructions: str,
        prompt: str,
        validate: Callable[[Extraction], None] | None = None,
        *, max_attempts: int = 3,
    ) -> Extraction:
        key = sha256(json.dumps([instructions, prompt]).encode("utf-8")).digest()
        if key in self.cache:
            cached = Extraction.model_validate_json(self.cache[key])
            if validate is not None:
                validate(cached)
            self.cache.move_to_end(key)
            tracer.code_span(trace_id, "extract_order", None, None, ["CACHE_HIT"])
            return cached

        schema = Extraction.model_json_schema()
        correction = ""
        attempts = 0
        for provider, model, client in self.routes:
            if attempts >= max_attempts:
                break
            now = self.clock()
            circuit = self.circuits[provider]
            if client is None or now < max(circuit.until, self.model_cooldowns.get((provider, model), 0)):
                continue

            async with tracer.span(trace_id, "extract_order", provider, model) as span:
                if attempts:
                    span.add_flags(["LLM_FALLBACK"])
                attempts += 1
                try:
                    async with asyncio.timeout(self.timeout):
                        reply = await client.generate(model, instructions, prompt + correction, schema)
                except (ProviderError, TimeoutError) as exc:
                    error = exc if isinstance(exc, ProviderError) else ProviderError(None, transient=True)
                    self._record_failure(circuit, error)
                    span.set_error(str(error))
                    continue

                circuit.failures = 0
                span.set_usage(
                    reply.usage, reply.input_tokens, reply.output_tokens,
                    reply.thinking_tokens, reply.cached_tokens,
                )
                span.row.ratelimit_remaining = reply.rate_limits or None
                self._record_rate_limits(provider, model, reply.rate_limits)
                try:
                    extraction = Extraction.model_validate_json(reply.text)
                    if validate is not None:
                        validate(extraction)
                except (ValidationError, ValueError) as exc:
                    span.set_error("Invalid structured extraction")
                    if not correction:
                        if isinstance(exc, ValidationError):
                            fields = [
                                str(error["loc"][0])
                                for error in exc.errors(include_input=False)[:6]
                                if error["loc"] and error["loc"][0] in Extraction.model_fields
                            ]
                            detail = ", ".join(field for field in fields if field) or "JSON structure"
                        else:
                            detail = "confidence or quantity"
                        correction = f"\nPrevious response failed validation. Recheck {detail}."
                    continue

                span.set_output(extraction)
                if self.cache_size > 0:
                    self.cache[key] = extraction.model_dump_json()
                    if len(self.cache) > self.cache_size:
                        self.cache.popitem(last=False)
                return extraction
        raise ExtractionUnavailable("No provider returned a validated extraction")

    def _record_failure(self, circuit: _Circuit, error: ProviderError) -> None:
        if error.status in (401, 403):
            circuit.until = float("inf")
        elif error.transient:
            circuit.failures += 1
            if circuit.failures >= 2 or error.status == 429:
                delay = error.retry_after if error.retry_after is not None else 30
                circuit.until = self.clock() + delay
                circuit.failures = 0

    def _record_rate_limits(self, provider: str, model: str, headers: dict[str, str]) -> None:
        remaining = headers.get("x-ratelimit-remaining-tokens", "")
        if remaining.isdecimal() and int(remaining) < 2_000:
            delay = duration_seconds(headers.get("x-ratelimit-reset-tokens"))
            self.model_cooldowns[(provider, model)] = self.clock() + (delay if delay is not None else 30)
