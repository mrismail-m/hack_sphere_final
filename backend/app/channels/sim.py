"""Local browser endpoint for exercising the same pipeline as WhatsApp."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
import json
import re
from secrets import randbelow, token_urlsafe
from typing import Any, AsyncIterator
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlmodel import Session, select
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from backend.app.channels.base import IncomingMessage, OutgoingMessage, SendResult
from backend.app.channels.outbound import process_inbound
from backend.app.config import get_settings
from backend.app.db import get_engine
from backend.app.domain.engine import customer_pid
from backend.app.models.customers import Customer
from backend.app.models.system import Message

router = APIRouter(prefix="/sim")
_COOKIE = "sim_session"
_LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost"}
_SESSION_ID = re.compile(r"[A-Za-z0-9_-]{43}")
_MAX_UPLOAD = 16 * 1024 * 1024
_IMAGE_LIMIT = 5 * 1024 * 1024
_PRIVATE_NUMBER = re.compile(
    r"(?<!\d)(?:\d{5}[- ]?\d{7}[- ]?\d|(?:\+?92[- .]?3\d{2}|03\d{2})[- .]?\d{3}[- .]?\d{4}|"
    r"\+[1-9]\d{7,14})(?!\d)"
)


@dataclass
class SimTurn:
    session_id: str
    replies: list[dict[str, Any]] = field(default_factory=list)


_turn: ContextVar[SimTurn | None] = ContextVar("sim_turn", default=None)
_listeners: dict[str, set[asyncio.Queue]] = {}
_documents: OrderedDict[tuple[str, str], tuple[bytes, str]] = OrderedDict()


class UploadTooLarge(MultiPartException):
    pass


class SimInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sender_e164: str = Field(pattern=r"^\+[1-9][0-9]{7,14}$")
    text: str | None = Field(default=None, max_length=4096)
    interactive_id: str | None = Field(default=None, pattern=r"^q[0-9]+:[^\s]{1,120}$")


def _check_local(request: Request) -> None:
    channels = {entry.strip().lower() for entry in get_settings().channels.split(",")}
    if "sim" not in channels or request.url.hostname not in _LOCAL_HOSTS:
        raise HTTPException(status_code=404)
    if request.client is None or request.client.host not in _LOCAL_HOSTS:
        raise HTTPException(status_code=404)
    origin = request.headers.get("origin")
    if origin and urlsplit(origin).netloc != request.url.netloc:
        raise HTTPException(status_code=403, detail="Origin must match the simulator")


def _session(request: Request) -> str:
    _check_local(request)
    session = request.cookies.get(_COOKIE, "")
    if not _SESSION_ID.fullmatch(session):
        raise HTTPException(status_code=403, detail="Open the simulator first")
    return session


@router.get("/session")
def session_details(request: Request, response: Response) -> dict:
    _check_local(request)
    current = request.cookies.get(_COOKIE, "")
    if not _SESSION_ID.fullmatch(current):
        response.set_cookie(_COOKIE, token_urlsafe(32), httponly=True, samesite="strict", path="/sim")
    response.headers["Cache-Control"] = "no-store"
    with Session(get_engine()) as db:
        customers = db.exec(select(Customer).order_by(Customer.id).limit(50)).all()
    return {"new_number": f"+999{randbelow(10**10):010d}", "customers": [
        {"phone": item.phone_e164, "label": item.phone_masked} for item in customers
    ]}


async def _bounded_body(request: Request) -> AsyncIterator[bytes]:
    received = 0
    async for part in request.stream():
        received += len(part)
        if received > _MAX_UPLOAD + 64 * 1024:
            raise UploadTooLarge("Upload is too large")
        yield part


async def _parse_request(request: Request) -> tuple[SimInput, bytes | None, str | None]:
    kind = request.headers.get("content-type", "").split(";", 1)[0].lower()
    if kind == "application/json":
        body = bytearray()
        async for data in _bounded_body(request):
            body.extend(data)
            if len(body) > 8192 * 4:
                raise HTTPException(status_code=413, detail="Message is too large")
        return SimInput.model_validate_json(body), None, None
    if kind != "multipart/form-data":
        raise HTTPException(status_code=415, detail="Expected JSON or a multipart upload")

    form = await MultiPartParser(
        request.headers, _bounded_body(request), max_files=1, max_fields=3
    ).parse()
    try:
        fields = {key: value for key, value in form.items() if key != "media"}
        incoming = SimInput.model_validate(fields)
        upload = form.get("media")
        if not isinstance(upload, UploadFile):
            raise HTTPException(status_code=422, detail="Attach an audio file or image")
        mime = (upload.content_type or "").split(";", 1)[0].lower()
        limits = {"audio/ogg": _MAX_UPLOAD, "audio/webm": _MAX_UPLOAD,
                  "image/png": _IMAGE_LIMIT, "image/jpeg": _IMAGE_LIMIT}
        if mime not in limits:
            raise HTTPException(status_code=415, detail="Unsupported audio or image type")
        contents = await upload.read(limits[mime] + 1)
        if len(contents) > limits[mime]:
            raise HTTPException(status_code=413, detail="Upload is too large")
        signatures = {
            "audio/ogg": b"OggS", "audio/webm": b"\x1a\x45\xdf\xa3",
            "image/png": b"\x89PNG\r\n\x1a\n", "image/jpeg": b"\xff\xd8\xff",
        }
        if not contents.startswith(signatures[mime]):
            raise HTTPException(status_code=415, detail="File does not match its media type")
        return incoming, contents, mime
    finally:
        await form.close()


def _record(direction: str, phone: str, message_id: str, kind: str, text: str | None,
            reply_for: str | None = None) -> None:
    with Session(get_engine()) as db:
        db.add(Message(
            customer_id=customer_pid(phone), channel="sim", direction=direction,
            type=kind, provider_msg_id=message_id, reply_for_msg_id=reply_for,
            text_redacted=_PRIVATE_NUMBER.sub("<PRIVATE>", text) if text is not None else None,
            send_status="sent" if direction == "out" else None,
        ))
        db.commit()


@router.post("/inbound")
async def inbound(request: Request) -> dict:
    session = _session(request)
    try:
        data, contents, mime = await _parse_request(request)
    except UploadTooLarge:
        raise HTTPException(status_code=413, detail="Upload is too large") from None
    except (ValidationError, MultiPartException):
        raise HTTPException(status_code=422, detail="Invalid message or phone number") from None

    text = data.text.strip() if data.text else None
    if sum(bool(value) for value in (text, data.interactive_id, contents)) != 1:
        raise HTTPException(status_code=422, detail="Send one message, selection, or attachment")

    started = datetime.now(UTC)
    provider_id = str(uuid4())
    kind = "text" if text else "interactive" if data.interactive_id else "image" if mime and mime.startswith("image/") else "audio"
    message = IncomingMessage(
        channel="sim", provider_msg_id=provider_id, sender_e164=data.sender_e164,
        ts=started, type=kind, text=text, interactive_id=data.interactive_id,
        media_bytes=contents, media_mime=mime,
    )
    turn = SimTurn(session)
    context = _turn.set(turn)
    try:
        _record("in", data.sender_e164, provider_id, kind, text)
        await process_inbound(message)
    finally:
        _turn.reset(context)
    return {"message_id": provider_id, "replies": turn.replies}


async def send_sim(message: OutgoingMessage) -> SendResult:
    turn = _turn.get()
    if turn is None:
        return SendResult(False, None, "SIM_SESSION_REQUIRED")
    provider_id = str(uuid4())
    data = {
        "id": provider_id,
        "text": message.text,
        "sent_at": datetime.now(UTC).isoformat(),
        "buttons": [asdict(button) for button in message.buttons],
        "rows": [asdict(row) for row in message.list_rows],
    }
    if message.document is not None:
        if len(message.document) > _MAX_UPLOAD:
            return SendResult(False, None, "SIM_DOCUMENT_TOO_LARGE")
        file_id = str(uuid4())
        filename = message.filename or "invoice.pdf"
        _documents[(turn.session_id, file_id)] = (message.document, filename)
        if len(_documents) > 16:
            _documents.popitem(last=False)
        data["attachment"] = {"url": f"/sim/documents/{file_id}", "filename": filename}

    _record("out", message.to_e164, provider_id, "document" if message.document else "text",
            message.text, message.reply_for_msg_id)
    turn.replies.append(data)
    for listener in _listeners.get(turn.session_id, ()):
        if not listener.full():
            listener.put_nowait(data)
    return SendResult(True, provider_id)


@router.get("/events")
async def events(request: Request) -> StreamingResponse:
    session = _session(request)

    async def stream() -> AsyncIterator[str]:
        queue: asyncio.Queue = asyncio.Queue(maxsize=16)
        listeners = _listeners.setdefault(session, set())
        listeners.add(queue)
        try:
            yield ": connected\n\n"
            while True:
                try:
                    data = await asyncio.wait_for(queue.get(), timeout=15)
                except TimeoutError:
                    yield ": keep-alive\n\n"
                    continue
                yield f"event: message_out\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
        finally:
            listeners.discard(queue)
            if not listeners:
                _listeners.pop(session, None)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})


@router.get("/documents/{file_id}")
async def document(request: Request, file_id: str) -> Response:
    session = _session(request)
    saved = _documents.get((session, file_id))
    if saved is None:
        raise HTTPException(status_code=404, detail="Attachment expired")
    contents, filename = saved
    filename = re.sub(r"[^-_.a-zA-Z0-9]", "_", filename)[:100].strip(".") or "invoice.pdf"
    return Response(contents, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{filename}"',
        "Cache-Control": "no-store",
    })
