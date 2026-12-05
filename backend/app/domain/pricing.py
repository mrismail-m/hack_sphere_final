"""Pricing in integer paisa (arch §9.1, D-003, D-012, D-028). The LLM never computes any of this.

Rules: effective-dated daily prices; bulk tier applies to every unit once the SKU total in the order meets it;
piece pricing for dozen products (whole dozens at the dozen price, the rest per piece); each line rounded
half-up to whole rupees; order total = sum of rounded lines.
"""
from collections import defaultdict
from dataclasses import dataclass

from sqlmodel import Session, select

from backend.app.config import get_settings
from backend.app.domain.memory import history_shares
from backend.app.domain.stock import available_base
from backend.app.models import BulkRule, Price, Product
from backend.app.models.common import utcnow


@dataclass
class PricedLine:
    sku: str
    qty_base: int
    unit_price_paisa: int          # per sale unit, after bulk
    base_price_paisa: int          # per sale unit, before bulk
    pricing_rule: str              # base | bulk>=10kg | piece
    line_total_paisa: int          # rounded to whole rupees
    saving_paisa: int = 0          # vs base price, for the invoice


def current_price_paisa(session: Session, sku: str) -> int | None:
    """Latest price with effective_from <= now, per sale unit."""
    row = session.exec(
        select(Price).where(Price.sku == sku, Price.effective_from <= utcnow())
        .order_by(Price.effective_from.desc(), Price.id.desc())
    ).first()
    return row.price_paisa if row else None


def round_line(paisa: int) -> int:
    """Half-up to ROUND_LINE_TO paisa (100 = whole rupees, D-028)."""
    step = get_settings().round_line_to
    return (paisa + step // 2) // step * step


def _per_base(qty_base: int, price_per_sale_unit: int, per: int) -> int:
    """qty_base * price / base_per_sale_unit, half-up to the paisa."""
    return (qty_base * price_per_sale_unit + per // 2) // per


def bulk_tier(session: Session, sku: str, sku_total_base: int) -> BulkRule | None:
    """Highest tier whose minimum the SKU total meets."""
    return session.exec(
        select(BulkRule).where(BulkRule.sku == sku, BulkRule.min_qty_base <= sku_total_base,
                               BulkRule.effective_from <= utcnow())
        .order_by(BulkRule.min_qty_base.desc())
    ).first()


def _fmt_min(product: Product, min_base: int) -> str:
    qty = min_base / product.base_per_sale_unit
    return f"{int(qty) if qty == int(qty) else qty}{product.sale_unit}"


def price_line(session: Session, sku: str, qty_base: int, sku_total_base: int | None = None,
               base_price_paisa: int | None = None) -> PricedLine:
    """Price one line. `sku_total_base` is the SKU total across the order (bulk scope);
    `base_price_paisa` overrides today's price (locked price of an unchanged line)."""
    product = session.get(Product, sku)
    if product is None:
        raise ValueError(f"unknown sku {sku}")
    base = base_price_paisa if base_price_paisa is not None else current_price_paisa(session, sku)
    if base is None:
        raise ValueError(f"no price for {sku}")
    per = product.base_per_sale_unit
    total_base = qty_base if sku_total_base is None else sku_total_base
    full = round_line(_per_base(qty_base, base, per))

    tier = bulk_tier(session, sku, total_base)
    if tier is not None and tier.unit_price_paisa < base:
        line = round_line(_per_base(qty_base, tier.unit_price_paisa, per))
        return PricedLine(sku, qty_base, tier.unit_price_paisa, base, f"bulk>={_fmt_min(product, tier.min_qty_base)}",
                          line, full - line)

    if product.piece_price_paisa is not None and per > 1 and qty_base % per:
        # Whole dozens at the dozen price, the rest per piece (arch §9.1).
        line = round_line((qty_base // per) * base + (qty_base % per) * product.piece_price_paisa)
        return PricedLine(sku, qty_base, base, base, "piece", line, 0)

    return PricedLine(sku, qty_base, base, base, "base", full, 0)


def price_order(session: Session, lines: list[tuple[str, int]],
                locked: dict[str, int] | None = None) -> tuple[list[PricedLine], int]:
    """Price (sku, qty_base) lines together so bulk sees the SKU total (BULK_SCOPE=sku_total).

    `locked` maps sku -> base price to keep (unchanged lines of a confirmed order)."""
    totals: dict[str, int] = defaultdict(int)
    if get_settings().bulk_scope == "sku_total":
        for sku, qty in lines:
            totals[sku] += qty
    priced = [price_line(session, sku, qty, totals.get(sku), (locked or {}).get(sku)) for sku, qty in lines]
    return priced, sum(p.line_total_paisa for p in priced)


@dataclass
class SubstituteDiff:
    unit_diff_paisa: int           # substitute - original, per sale unit (negative = cheaper)
    line_diff_paisa: int           # for the requested quantity


def substitute_diff(session: Session, original_sku: str, substitute_sku: str, qty_base: int) -> SubstituteDiff:
    """FR-4.2: the exact price difference, from DB prices."""
    orig = price_line(session, original_sku, qty_base)
    sub = price_line(session, substitute_sku, qty_base)
    return SubstituteDiff(sub.base_price_paisa - orig.base_price_paisa, sub.line_total_paisa - orig.line_total_paisa)


def find_substitutes(session: Session, sku: str, qty_base: int, customer_id: str | None = None) -> list[str]:
    """Same group, active, enough stock; ranked by this customer's history, then price closeness."""
    product = session.get(Product, sku)
    if product is None or not product.group_key:
        return []
    others = session.exec(select(Product).where(Product.group_key == product.group_key, Product.sku != sku,
                                                Product.active == True)).all()  # noqa: E712
    candidates = [p.sku for p in others if available_base(session, p.sku) >= qty_base]
    if not candidates:
        return []
    shares = history_shares(session, customer_id, candidates) if customer_id else {}
    orig_price = current_price_paisa(session, sku) or 0
    return sorted(candidates, key=lambda s: (-shares.get(s, 0.0),
                                             abs((current_price_paisa(session, s) or 0) - orig_price), s))
