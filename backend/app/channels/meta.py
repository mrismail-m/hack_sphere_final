"""Meta Cloud API webhook and text delivery for the first milestone."""

from datetime import UTC, datetime
import hashlib
import hmac
import json
import re
from typing import Any

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import PlainTextResponse
import httpx
from pydantic import BaseModel, Field, ValidationError

from backend.app.channels.base import IncomingMessage, OutgoingMessage, SendResult
from backend.app.channels.outbound import process_inbound
from backend.app.config import get_settings

router = APIRouter()
_GRAPH_URL = "https://graph.facebook.com"
_E164 = re.compile(r"[1-9][0-9]{1,14}")
_MAX_WEBHOOK_BYTES = 1024 * 1024


class _Text(BaseModel):
    body: str


class _MetaMessage(BaseModel):
    id: str
    timestamp: int
    type: str
    text: _Text | None = None
    sender: str = Field(validation_alias="from")


def _objects(value: Any) -> list[dict[str, Any]]:
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def _parse_messages(payload: dict[str, Any], phone_number_id: str) -> list[IncomingMessage]:
    messages = []
    for entry in _objects(payload.get("entry")):
        for change in _objects(entry.get("changes")):
            details = change.get("value")
            if change.get("field") != "messages" or not isinstance(details, dict):
                continue
            metadata = details.get("metadata")
            if not isinstance(metadata, dict) or metadata.get("phone_number_id") != phone_number_id:
                continue
            for item in _objects(details.get("messages")):
                try:
                    item = _MetaMessage.model_validate(item)
                    if item.type != "text" or item.text is None or not item.text.body.strip():
                        continue
                    if not item.id or not _E164.fullmatch(item.sender):
                        continue
                    received = datetime.fromtimestamp(item.timestamp, tz=UTC)
                except (ValidationError, ValueError, OverflowError, OSError):
                    continue
                messages.append(IncomingMessage(
                    channel="meta", provider_msg_id=item.id, sender_e164=f"+{item.sender}",
                    ts=received, type="text", text=item.text.body,
                ))
    return messages


@router.get("/webhook/meta", response_class=PlainTextResponse)
async def verify_webhook(request: Request) -> PlainTextResponse:
    query = request.query_params
    token = get_settings().meta_verify_token
    challenge = query.get("hub.challenge")
    candidate = query.get("hub.verify_token", "")
    if not (
        token and challenge and query.get("hub.mode") == "subscribe"
        and hmac.compare_digest(candidate.encode(), token.encode())
    ):
        raise HTTPException(status_code=403, detail="Webhook verification failed")
    return PlainTextResponse(challenge)


@router.post("/webhook/meta")
async def receive_webhook(request: Request, background_tasks: BackgroundTasks) -> dict[str, str]:
    settings = get_settings()
    if "meta" not in {name.strip().lower() for name in settings.channels.split(",")}:
        raise HTTPException(status_code=404)

    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > _MAX_WEBHOOK_BYTES:
            raise HTTPException(status_code=413, detail="Webhook body too large")
        raw.extend(chunk)

    if settings.verify_signatures:
        key = settings.meta_app_secret
        header = request.headers.get("X-Hub-Signature-256", "")
        if not key or not re.fullmatch(r"sha256=[0-9a-f]{64}", header):
            raise HTTPException(status_code=401, detail="Invalid webhook signature")
        signature = "sha256=" + hmac.new(key.encode(), raw, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(header, signature):
            raise HTTPException(status_code=401, detail="Invalid webhook signature")

    try:
        payload = json.loads(raw)
    except (UnicodeDecodeError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid webhook JSON") from None
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Invalid webhook JSON")
    if payload.get("object") == "whatsapp_business_account":
        for message in _parse_messages(payload, settings.meta_phone_number_id):
            background_tasks.add_task(process_inbound, message)
    return {"status": "accepted"}


def _text_body(message: OutgoingMessage) -> str:
    choices = message.buttons or message.list_rows
    if not choices:
        return message.text[:4096]
    options = "\n" + "\n".join(f"{index}. {option.title[:24]}" for index, option in enumerate(choices[:10], 1))
    return message.text[:4096 - len(options)] + options


async def send_text(message: OutgoingMessage) -> SendResult:
    settings = get_settings()
    phone_id = settings.meta_phone_number_id
    version = settings.graph_api_version
    if not (
        settings.meta_access_token and re.fullmatch(r"[0-9]+", phone_id)
        and re.fullmatch(r"v[0-9]+\.[0-9]+", version)
    ):
        return SendResult(False, None, "META_NOT_CONFIGURED")

    recipient = message.to_e164.removeprefix("+")
    if not _E164.fullmatch(recipient):
        return SendResult(False, None, "INVALID_RECIPIENT")
    if message.document is not None:
        return SendResult(False, None, "META_DOCUMENT_UNSUPPORTED")
    body = _text_body(message)
    if not body.strip():
        return SendResult(False, None, "EMPTY_MESSAGE")

    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": recipient,
        "type": "text",
        "text": {"preview_url": False, "body": body},
    }
    if message.reply_for_msg_id:
        payload["context"] = {"message_id": message.reply_for_msg_id}

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                f"{_GRAPH_URL}/{version}/{phone_id}/messages",
                headers={"Authorization": f"Bearer {settings.meta_access_token}"},
                json=payload,
            )
    except httpx.RequestError:
        return SendResult(False, None, "META_UNREACHABLE")

    try:
        data = response.json()
    except ValueError:
        return SendResult(False, None, f"META_HTTP_{response.status_code}")
    if not isinstance(data, dict):
        return SendResult(False, None, "META_INVALID_RESPONSE")
    if not response.is_success:
        failure = data.get("error")
        code = failure.get("code") if isinstance(failure, dict) else None
        return SendResult(
            False, None, str(code) if isinstance(code, int) else f"META_HTTP_{response.status_code}"
        )
    records = _objects(data.get("messages"))
    message_id = records[0].get("id") if records else None
    if not isinstance(message_id, str) or not message_id:
        return SendResult(False, None, "META_INVALID_RESPONSE")
    return SendResult(True, message_id)
