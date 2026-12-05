"""Route an outbound reply back through its originating channel."""

import asyncio
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import monotonic

from backend.app.channels.base import Channel, IncomingMessage, OutgoingMessage, SendResult
from backend.app.config import get_settings

_source: ContextVar[Channel | None] = ContextVar("customer_reply_channel", default=None)


@dataclass
class _RecipientPacing:
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    next_send: float = 0.0
    callers: int = 0


_pacing: dict[tuple[Channel, str], _RecipientPacing] = {}


async def process_inbound(msg: IncomingMessage) -> None:
    from backend.app.pipeline.orchestrator import process_message

    token = _source.set(msg.channel)
    try:
        await process_message(msg)
    finally:
        _source.reset(token)


async def send(msg: OutgoingMessage) -> SendResult:
    channel = _source.get()
    settings = get_settings()
    enabled = {name.strip().lower() for name in settings.channels.split(",")}
    if channel is None:
        return SendResult(False, None, "NO_REPLY_CHANNEL")
    if channel not in enabled:
        return SendResult(False, None, "CHANNEL_DISABLED")
    if channel == "sim":
        from backend.app.channels.sim import send_sim

        return await send_sim(msg)
    if channel == "baileys":
        from backend.app.channels.baileys import send_baileys

        sender = send_baileys
    elif channel == "meta":
        from backend.app.channels.meta import send_text

        sender = send_text
    else:
        return SendResult(False, None, "CHANNEL_UNAVAILABLE")

    key = (channel, msg.to_e164)
    pacing = _pacing.setdefault(key, _RecipientPacing())
    pacing.callers += 1
    try:
        async with pacing.lock:
            wait = pacing.next_send - monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            pacing.next_send = monotonic() + max(settings.outbound_min_interval_ms, 0) / 1000
            return await sender(msg)
    finally:
        pacing.callers -= 1
        if pacing.callers == 0:
            # Retain the next-send time for messages that arrive just after this one.
            delay = max(0, pacing.next_send - monotonic())
            asyncio.get_running_loop().call_later(delay, _expire, key, pacing)


def _expire(key: tuple[Channel, str], pacing: _RecipientPacing) -> None:
    if pacing.callers == 0 and pacing.next_send <= monotonic() and _pacing.get(key) is pacing:
        _pacing.pop(key)
