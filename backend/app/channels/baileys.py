"""Baileys WhatsApp Web bridge adapter (inbound webhook + outbound HTTP bridge)."""
from __future__ import annotations

import base64
from datetime import UTC, datetime
import re
from typing import Any, Literal

from fastapi import APIRouter, BackgroundTasks, HTTPException
import httpx
from pydantic import BaseModel, Field

from backend.app.channels.base import IncomingMessage, OutgoingMessage, SendResult
from backend.app.channels.outbound import process_inbound
from backend.app.config import get_settings

router = APIRouter()
_E164 = re.compile(r"^\+?[1-9][0-9]{6,14}$")


class BaileysInbound(BaseModel):
    provider_msg_id: str = Field(min_length=1, max_length=256)
    sender_e164: str = Field(min_length=7, max_length=20)
    timestamp: int | float | None = None
    type: Literal["text", "audio", "image", "interactive", "unsupported"] = "text"
    text: str | None = None
    media_base64: str | None = None
    media_mime: str | None = None
    interactive_id: str | None = None
    interactive_title: str | None = None


def _normalize_e164(raw: str) -> str:
    cleaned = raw.strip().split("@")[0]
    if not _E164.fullmatch(cleaned):
        raise ValueError("Invalid sender phone")
    return cleaned if cleaned.startswith("+") else f"+{cleaned}"


@router.post("/webhook/baileys")
async def receive_baileys(body: BaileysInbound, background_tasks: BackgroundTasks) -> dict[str, str]:
    settings = get_settings()
    if "baileys" not in {name.strip().lower() for name in settings.channels.split(",")}:
        raise HTTPException(status_code=404, detail="Baileys channel disabled")

    try:
        sender = _normalize_e164(body.sender_e164)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    media_bytes: bytes | None = None
    if body.media_base64:
        try:
            media_bytes = base64.b64decode(body.media_base64, validate=True)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid media_base64") from exc

    ts = datetime.fromtimestamp(body.timestamp, tz=UTC) if body.timestamp else datetime.now(UTC)
    msg = IncomingMessage(
        channel="baileys",
        provider_msg_id=body.provider_msg_id,
        sender_e164=sender,
        ts=ts,
        type=body.type,
        text=body.text,
        media_bytes=media_bytes,
        media_mime=body.media_mime,
        interactive_id=body.interactive_id,
        interactive_title=body.interactive_title,
    )
    background_tasks.add_task(process_inbound, msg)
    return {"status": "accepted"}


@router.get("/webhook/baileys/status")
async def baileys_status() -> dict[str, Any]:
    url = get_settings().baileys_bridge_url.rstrip("/") + "/status"
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPError as exc:
        return {"connected": False, "qr": None, "error": str(exc)}


def _format_body(message: OutgoingMessage) -> str:
    choices = message.buttons or message.list_rows
    if not choices:
        return message.text[:4096]
    options = "\n" + "\n".join(f"{i}. {opt.title}" for i, opt in enumerate(choices[:10], 1))
    return message.text[: 4096 - len(options)] + options


async def send_baileys(message: OutgoingMessage) -> SendResult:
    url = get_settings().baileys_bridge_url.rstrip("/") + "/send"
    payload: dict[str, Any] = {
        "to_e164": message.to_e164,
        "text": _format_body(message),
        "buttons": [{"id": b.id, "title": b.title} for b in message.buttons],
        "list_rows": [{"id": r.id, "title": r.title, "description": r.description} for r in message.list_rows],
        "reply_for_msg_id": message.reply_for_msg_id,
    }
    if message.document:
        payload["document_base64"] = base64.b64encode(message.document).decode("ascii")
        payload["filename"] = message.filename or "invoice.pdf"
        payload["caption"] = message.caption or ""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code >= 400:
                return SendResult(False, None, f"HTTP_{resp.status_code}", resp.text[:300])
            data = resp.json()
            return SendResult(True, data.get("provider_msg_id"))
    except httpx.HTTPError as exc:
        return SendResult(False, None, "BRIDGE_UNREACHABLE", str(exc))
