"""Customers, learned aliases, corrections and per-customer conversation state (arch §3, §5.1)."""
from datetime import datetime

from sqlmodel import Field, SQLModel

from backend.app.models.common import created_at, json_col, utcnow


class Customer(SQLModel, table=True):
    __tablename__ = "customers"

    id: str = Field(primary_key=True)  # "C-" + HMAC-SHA256(PHONE_PEPPER, e164)[:10]
    phone_e164: str = Field(unique=True, index=True)  # only used for sending
    phone_masked: str
    name: str | None = None
    customer_type: str = "household"  # household | wholesale; unknown numbers default to the stricter one
    credit_limit_paisa: int = 0  # D-017: new numbers start at 0
    opening_balance_paisa: int = 0
    default_payment: str = "credit"  # credit | cash
    first_seen_at: datetime = created_at()
    completed_orders: int = 0
    consent_shown_at: datetime | None = None
    lang_pref: str | None = None
    notes: str | None = None


class Alias(SQLModel, table=True):
    __tablename__ = "aliases"

    id: int | None = Field(default=None, primary_key=True)
    alias_norm: str = Field(index=True)
    phonetic_key: str = Field(index=True)
    sku: str = Field(foreign_key="products.sku", index=True)
    customer_id: str | None = Field(default=None, foreign_key="customers.id", index=True)  # NULL = global
    source: str = "catalog"  # catalog | owner | auto
    weight: int = 1  # +1 / -1
    hits: int = 0
    created_by: str = "system"
    created_at: datetime = created_at()


class Correction(SQLModel, table=True):
    __tablename__ = "corrections"

    id: int | None = Field(default=None, primary_key=True)
    decision_id: int | None = Field(default=None, foreign_key="decisions.id")
    customer_id: str | None = Field(default=None, foreign_key="customers.id")
    original_json: dict | None = json_col(dict)
    corrected_json: dict | None = json_col(dict)
    created_at: datetime = created_at()


class ConversationState(SQLModel, table=True):
    __tablename__ = "conversation_state"

    customer_id: str = Field(primary_key=True, foreign_key="customers.id")
    state: str = "idle"  # idle | asking | awaiting_confirmation | awaiting_owner
    active_order_id: str | None = None
    last_bot_message: str | None = None
    last_bot_at: datetime | None = None
    clarification_count: int = 0
    recent_inbound_ts: list | None = json_col(list)  # rapid-fire / burst detection
    updated_at: datetime = Field(default_factory=utcnow)


class PendingQuestion(SQLModel, table=True):
    """Only the head of the queue is ever sent; reply ids are `q{id}:{option_key}`."""

    __tablename__ = "pending_questions"

    id: int | None = Field(default=None, primary_key=True)
    customer_id: str = Field(foreign_key="customers.id", index=True)
    order_id: str | None = Field(default=None, foreign_key="orders.id", index=True)
    kind: str
    line_ref: int | None = None
    question_key: str  # ReplyPlan template key, e.g. "ask_substitute"
    options_json: dict | None = json_col(dict)  # {"facts": {...}, "options": [{key, label, description}], "context": {...}}
    affects_price: bool = False
    priority: int = 100
    status: str = "open"  # open | asked | answered | superseded | expired
    ui: str = "buttons"  # buttons | list | text
    asked_at: datetime | None = None
    answered_at: datetime | None = None
