"""Catalog, prices, bulk tiers and stock moves (arch §3). Money is integer paisa, quantities integer base units."""
from datetime import datetime

from sqlmodel import Field, SQLModel

from backend.app.models.common import created_at, json_col


class Product(SQLModel, table=True):
    __tablename__ = "products"

    sku: str = Field(primary_key=True)
    name_en: str
    name_ur: str | None = None
    group_key: str | None = Field(default=None, index=True)  # substitution/category group
    sale_unit: str  # kg | pack | dozen | litre | piece
    base_unit: str  # g | ml | piece | pack
    base_per_sale_unit: int  # 1000, 12, 1
    piece_price_paisa: int | None = None
    allowed_units: list | None = json_col(list)
    pack_sizes: dict | None = json_col(dict)  # e.g. {"bori": 50000} in base units
    aliases: list | None = json_col(list)
    reorder_level_base: int = 0
    active: bool = True


class Price(SQLModel, table=True):
    __tablename__ = "prices"

    id: int | None = Field(default=None, primary_key=True)
    sku: str = Field(foreign_key="products.sku", index=True)
    price_paisa: int  # per sale unit
    effective_from: datetime = created_at()
    source: str = "seed"  # seed | daily_file | owner


class BulkRule(SQLModel, table=True):
    __tablename__ = "bulk_rules"

    id: int | None = Field(default=None, primary_key=True)
    sku: str = Field(foreign_key="products.sku", index=True)
    min_qty_base: int
    unit_price_paisa: int  # per sale unit once the tier applies (D-012)
    effective_from: datetime = created_at()


class StockMove(SQLModel, table=True):
    """Append-only. available = sum(delta_base) per sku (D-011)."""

    __tablename__ = "stock_moves"

    id: int | None = Field(default=None, primary_key=True)
    sku: str = Field(foreign_key="products.sku", index=True)
    delta_base: int
    reason: str  # opening | import_set | order_confirm | order_edit | order_cancel | restock | owner_adjust
    order_id: str | None = Field(default=None, index=True)
    version: int | None = None
    actor: str = "system"
    created_at: datetime = created_at()
