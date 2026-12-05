"""Transport dedupe, chat log, audit log, traces/spans, runtime settings and import reports (arch §3, §15)."""
from datetime import datetime

from sqlmodel import Field, SQLModel

from backend.app.models.common import created_at, json_col, utcnow


class ProcessedMessage(SQLModel, table=True):
    __tablename__ = "processed_messages"

    provider: str = Field(primary_key=True)
    provider_msg_id: str = Field(primary_key=True)
    customer_id: str | None = None
    type: str | None = None
    text_hash: str | None = None
    media_sha256: str | None = None
    received_at: datetime = created_at()
    processed_at: datetime | None = None
    status: str = "received"


class Message(SQLModel, table=True):
    __tablename__ = "messages"

    id: int | None = Field(default=None, primary_key=True)
    customer_id: str | None = Field(default=None, index=True)
    direction: str  # in | out
    channel: str
    type: str
    text_redacted: str | None = None
    media_ref: str | None = None
    provider_msg_id: str | None = None
    send_status: str | None = None
    error: str | None = None
    reply_for_msg_id: str | None = Field(default=None, index=True)
    created_at: datetime = created_at()


class AuditLog(SQLModel, table=True):
    """hash = sha256(prev_hash + canonical_json(row)); triggers in db.py block UPDATE/DELETE."""

    __tablename__ = "audit_log"

    id: int | None = Field(default=None, primary_key=True)
    ts: datetime = Field(default_factory=utcnow)
    actor: str
    action: str
    entity: str
    entity_id: str | None = None
    before_json: dict | None = json_col(dict)
    after_json: dict | None = json_col(dict)
    reason: str | None = None
    prev_hash: str | None = None
    hash: str


class Trace(SQLModel, table=True):
    __tablename__ = "traces"

    trace_id: str = Field(primary_key=True)
    provider_msg_id: str | None = None
    customer_pid: str | None = Field(default=None, index=True)
    channel: str | None = None
    started_at: datetime = Field(default_factory=utcnow)
    ended_at: datetime | None = None
    latency_ms: int | None = None
    total_tokens: int | None = None  # sum of reported tokens only (D-010)
    flags: list | None = json_col(list)
    git_sha: str | None = None


class Span(SQLModel, table=True):
    """Token columns come only from provider usage fields; NULL + tokens_reported=False otherwise (D-010)."""

    __tablename__ = "spans"

    span_id: str = Field(primary_key=True)
    trace_id: str = Field(foreign_key="traces.trace_id", index=True)
    parent_span_id: str | None = None
    step: str
    status: str = "ok"
    started_at: datetime = Field(default_factory=utcnow)
    ended_at: datetime | None = None
    latency_ms: int | None = None
    provider: str = "code"  # gemini | groq | local | code
    model_requested: str | None = None
    model_responded: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    thinking_tokens: int | None = None
    cached_tokens: int | None = None
    total_tokens: int | None = None
    audio_seconds: float | None = None
    tokens_reported: bool = False
    raw_usage_json: dict | None = json_col(dict)
    ratelimit_remaining: dict | None = json_col(dict)
    input_redacted: str | None = None
    output_json: dict | list | None = json_col()
    risk_flags: list | None = json_col(list)
    confidence: float | None = None
    error: str | None = None
    order_id: str | None = None
    version: int | None = None
    prompt_version: str | None = None
    git_sha: str | None = None


class Setting(SQLModel, table=True):
    """Runtime overrides of config/thresholds.yaml (audited)."""

    __tablename__ = "settings"

    key: str = Field(primary_key=True)
    value_json: dict | list | str | int | float | bool | None = json_col()
    updated_by: str = "system"
    updated_at: datetime = Field(default_factory=utcnow)


class ImportRun(SQLModel, table=True):
    __tablename__ = "imports"

    id: int | None = Field(default=None, primary_key=True)
    kind: str
    filename: str
    sha256: str
    rows_ok: int = 0
    rows_err: int = 0
    errors_json: list | None = json_col(list)
    created_at: datetime = created_at()
