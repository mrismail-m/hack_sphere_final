"""Normalized provider response metadata for routing and tracing."""

import re
from dataclasses import dataclass, field
from typing import Any

import httpx


@dataclass(frozen=True)
class ModelReply:
    text: str
    usage: dict[str, Any] | None
    input_tokens: int | None = None
    output_tokens: int | None = None
    thinking_tokens: int | None = None
    cached_tokens: int | None = None
    rate_limits: dict[str, str] = field(default_factory=dict)


class ProviderError(Exception):
    def __init__(
        self, status: int | None, *, transient: bool = False, retry_after: float | None = None
    ) -> None:
        self.status = status
        self.transient = transient or status in (408, 429) or (status is not None and status >= 500)
        self.retry_after = retry_after
        super().__init__(f"HTTP {status}" if status is not None else "Provider unavailable")


def from_sdk_error(error: Exception) -> ProviderError:
    status = getattr(error, "status_code", None) or getattr(error, "code", None)
    response = getattr(error, "response", None)
    headers = getattr(response, "headers", {})
    return ProviderError(
        status if isinstance(status, int) else None,
        transient=isinstance(error, (httpx.TransportError, TimeoutError, ConnectionError)),
        retry_after=duration_seconds(headers.get("retry-after")),
    )


def duration_seconds(value: str | None) -> float | None:
    if not value:
        return None
    if re.fullmatch(r"\d+(?:\.\d+)?", value):
        return float(value)
    match = re.fullmatch(r"(?:(\d+)m)?(\d+(?:\.\d+)?)s", value)
    if not match:
        return None
    return 60 * int(match[1] or 0) + float(match[2])
