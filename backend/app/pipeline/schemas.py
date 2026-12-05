"""Structured language input shared by the pipeline and the domain engine."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Intent = Literal[
    "new_order", "add_items", "edit_order", "repeat_last", "repeat_usual",
    "answer", "cancel_order", "complaint", "price_dispute",
    "price_or_stock_query", "balance_query", "general_question",
    "request_human", "greeting", "out_of_scope", "unclear",
]
Unit = Literal[
    "kg", "g", "litre", "ml", "dozen", "piece", "pack", "bag", "ser",
    "maund", "unknown",
]


class Line(BaseModel):
    model_config = ConfigDict(extra="forbid")

    raw_span: str
    item: str
    quantity: float | None
    quantity_text: str | None
    unit: Unit
    unit_text: str | None
    brand: str | None
    is_history_ref: bool
    confidence: float = Field(ge=0, le=1)


class Edit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    op: Literal["remove", "set_quantity", "add", "replace", "change_delivery"]
    target: str | None
    quantity: float | None
    quantity_text: str | None
    unit: Unit | None
    delivery_when: str | None


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["yes", "no", "option", "quantity", "unit", "free_text"]
    option_index: int | None
    quantity: float | None
    unit: Unit | None
    text: str | None


class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transcript: str | None
    intent: Intent
    intent_confidence: float
    lines: list[Line]
    edits: list[Edit]
    answer_to_pending: Answer | None
    payment_hint: Literal["cash", "credit", "unknown"]
    stated_amount_rs: int | None
    language: Literal["urdu", "roman_urdu", "english", "mixed"]
