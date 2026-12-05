"""In-process SSE broadcaster for live dashboard updates."""
from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from backend.app.domain.contracts import DomainEvent

router = APIRouter()

_subscribers: set[tuple[asyncio.AbstractEventLoop, asyncio.Queue[str]]] = set()


def _format_sse(event_type: str, payload: dict[str, Any]) -> str:
    data = json.dumps(payload, default=str)
    return f"event: {event_type}\ndata: {data}\n\n"


def publish(event: DomainEvent) -> None:
    """Broadcast a DomainEvent to all connected SSE clients without blocking."""
    frame = _format_sse(event.type, event.payload)
    for loop, queue in list(_subscribers):
        if loop.is_closed():
            _subscribers.discard((loop, queue))
            continue
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is loop:
            _enqueue(queue, frame)
        else:
            loop.call_soon_threadsafe(_enqueue, queue, frame)


def _enqueue(queue: asyncio.Queue[str], frame: str) -> None:
    if queue.full():
        try:
            queue.get_nowait()
        except asyncio.QueueEmpty:
            pass
    try:
        queue.put_nowait(frame)
    except asyncio.QueueFull:
        pass


@router.get("/api/events")
async def stream_events(request: Request) -> StreamingResponse:
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[str] = asyncio.Queue(maxsize=256)
    sub = (loop, queue)
    _subscribers.add(sub)

    async def _generate():
        try:
            yield ": connected\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    frame = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield frame
                except TimeoutError:
                    yield ": ping\n\n"
        finally:
            _subscribers.discard(sub)

    return StreamingResponse(
        _generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
