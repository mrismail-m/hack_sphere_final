"""Transport contracts shared by channel adapters and the pipeline."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

Channel = Literal["meta", "twilio", "sim", "baileys"]


@dataclass
class IncomingMessage:
    channel: Channel
    provider_msg_id: str
    sender_e164: str
    ts: datetime
    type: Literal["text", "audio", "image", "interactive", "unsupported"]
    text: str | None = None
    media_bytes: bytes | None = None
    media_mime: str | None = None
    interactive_id: str | None = None
    interactive_title: str | None = None


@dataclass
class Button:
    id: str
    title: str


@dataclass
class ListRow:
    id: str
    title: str
    description: str | None = None


@dataclass
class OutgoingMessage:
    to_e164: str
    text: str
    header: str | None = None
    footer: str | None = None
    buttons: list[Button] = field(default_factory=list)
    list_rows: list[ListRow] = field(default_factory=list)
    list_button: str | None = None
    document: bytes | None = None
    filename: str | None = None
    caption: str | None = None
    reply_for_msg_id: str | None = None


@dataclass
class SendResult:
    ok: bool
    provider_msg_id: str | None
    error_code: str | None = None
    error: str | None = None
