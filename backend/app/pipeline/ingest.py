"""Claim inbound IDs atomically, keyed by channel and provider message ID."""

from datetime import UTC, datetime

from sqlalchemy.dialects.sqlite import insert

from backend.app.db import immediate_session
from backend.app.models.system import ProcessedMessage


def claim_message(
    channel: str, provider_msg_id: str, customer_id: str, input_type: str,
    text_hash: str | None, media_sha256: str | None,
) -> bool:
    with immediate_session() as session:
        result = session.execute(
            insert(ProcessedMessage).values(
                provider=channel, provider_msg_id=provider_msg_id,
                customer_id=customer_id, type=input_type, text_hash=text_hash,
                media_sha256=media_sha256, status="processing",
            ).on_conflict_do_nothing()
        )
        return result.rowcount == 1


def finish_message(channel: str, provider_msg_id: str, status: str) -> None:
    with immediate_session() as session:
        row = session.get(ProcessedMessage, (channel, provider_msg_id))
        if row is not None:
            row.status = status
            row.processed_at = datetime.now(UTC)
