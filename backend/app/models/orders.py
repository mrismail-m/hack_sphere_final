"""Orders, immutable versions and lines, the AR ledger and the owner decision queue (arch §3, §5.2)."""
from datetime import date, datetime

from sqlmodel import Field, SQLModel

from backend.app.models.common import created_at, json_col, utcnow


class Order(SQLModel, table=True):
    __tablename__ = "orders"

    id: str = Field(primary_key=True)  # "ORD-0001"
    customer_id: str = Field(foreign_key="customers.id", index=True)
    status: str = Field(default="draft", index=True)
    current_version: int = 0  # 0 = mutable draft
    payment_mode: str | None = None  # credit | cash
    delivery_date: date | None = None
    content_hash: str | None = Field(default=None, index=True)  # sha256 of sorted sku:qty_base
    raw_text_hash: str | None = None
    media_sha256: str | None = None
    channel: str | None = None
    source_msg_id: str | None = None
    flags: list | None = json_col(list)
    created_at: datetime = created_at()
    updated_at: datetime = Field(default_factory=utcnow)


class OrderVersion(SQLModel, table=True):
    """Version >= 1 is immutable."""

    __tablename__ = "order_versions"

    order_id: str = Field(primary_key=True, foreign_key="orders.id")
    version: int = Field(primary_key=True)
    reason: str = "initial"  # initial | customer_edit | owner_edit | delivery_change
    subtotal_paisa: int = 0
    discount_paisa: int = 0
    total_paisa: int = 0
    delivery_date: date | None = None
    diff_json: dict | None = json_col(dict)
    pdf_en_path: str | None = None
    pdf_ur_path: str | None = None
    created_by: str = "system"
    created_at: datetime = created_at()


class OrderLine(SQLModel, table=True):
    __tablename__ = "order_lines"

    order_id: str = Field(primary_key=True, foreign_key="orders.id")
    version: int = Field(primary_key=True)
    line_no: int = Field(primary_key=True)
    sku: str = Field(foreign_key="products.sku")
    qty_base: int
    display_qty: str
    display_unit: str
    unit_price_paisa: int
    pricing_rule: str = "base"  # base | bulk>=10kg | piece
    line_total_paisa: int
    source_text: str | None = None
    match_method: str | None = None  # alias | owner_alias | fuzzy | history | llm_pick
    match_score: float | None = None
    substituted_from_sku: str | None = None
    price_locked_at: datetime | None = None


class LedgerEntry(SQLModel, table=True):
    """Append-only. Balance = sum(AR debits) - sum(AR credits)."""

    __tablename__ = "ledger_entries"

    id: int | None = Field(default=None, primary_key=True)
    txn_id: str = Field(index=True)
    customer_id: str = Field(foreign_key="customers.id", index=True)
    account: str  # AR | SALES | CASH
    direction: str  # debit | credit
    amount_paisa: int
    kind: str  # opening | credit_sale | reversal | payment | owner_adjust
    order_id: str | None = Field(default=None, index=True)
    version: int | None = None
    actor: str = "system"
    created_at: datetime = created_at()


class Decision(SQLModel, table=True):
    """The owner's "needs your decision" queue."""

    __tablename__ = "decisions"

    id: int | None = Field(default=None, primary_key=True)
    order_id: str | None = Field(default=None, foreign_key="orders.id", index=True)
    customer_id: str | None = Field(default=None, foreign_key="customers.id", index=True)
    kind: str  # flag name
    flags: list | None = json_col(list)
    summary_redacted: str | None = None
    proposed_action_json: dict | None = json_col(dict)
    status: str = Field(default="open", index=True)  # open | approved | corrected | rejected
    resolution_json: dict | None = json_col(dict)
    created_at: datetime = created_at()
    resolved_at: datetime | None = None
