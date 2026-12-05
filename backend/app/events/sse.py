"""In-process owner event stream. The REST API remains the source of truth."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
import json
from time import time
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from backend.app.domain.contracts import DomainEvent
from backend.app.owner.auth import OwnerSession, require_owner

router = APIRouter()
_listeners: set[asyncio.Queue[DomainEvent]] = set()


def publish(event: DomainEvent) -> None:
    for listener in tuple(_listeners):
        if listener.full():
            listener.get_nowait()
        listener.put_nowait(event)


async def subscribe(expires_at: int) -> AsyncIterator[str]:
    queue: asyncio.Queue[DomainEvent] = asyncio.Queue(maxsize=32)
    _listeners.add(queue)
    try:
        yield ": connected\n\n"
        while (remaining := expires_at - time()) > 0:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=min(15, remaining))
            except TimeoutError:
                if expires_at > time():
                    yield ": keep-alive\n\n"
                continue
            # Subscribers refetch the board, so no private fields need to be streamed.
            yield "event: shop_update\ndata: " + json.dumps({"type": event.type}) + "\n\n"
    finally:
        _listeners.discard(queue)


@router.get("/api/events")
async def events(owner: Annotated[OwnerSession, Depends(require_owner)]) -> StreamingResponse:
    return StreamingResponse(subscribe(owner.expires_at), media_type="text/event-stream", headers={
        "Cache-Control": "no-store",
        "X-Accel-Buffering": "no",
    })
