"""Customer memory from SQL history (arch §7.4, FR-2.2). The LLM never sees history; it only flags a reference."""
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from statistics import median

from sqlmodel import Session, select

from backend.app.models import Order, OrderLine, Product

# Orders that really happened (or will): history counts them.
PAST_STATUSES = ("confirmed", "packed", "out_for_delivery", "delivered")
HALF_LIFE_DAYS = 30
USUAL_LAST_N = 5
USUAL_MIN_SHARE = 0.5


@dataclass
class HistoryLine:
    sku: str
    qty_base: int
    display_qty: str
    display_unit: str
    order_id: str
    ordered_at: datetime


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def past_orders(session: Session, customer_id: str) -> list[Order]:
    """Newest first."""
    return list(session.exec(
        select(Order).where(Order.customer_id == customer_id, Order.status.in_(PAST_STATUSES))
        .order_by(Order.created_at.desc(), Order.id.desc())
    ).all())


def order_lines(session: Session, order: Order) -> list[OrderLine]:
    """Lines of the order's current (latest) version."""
    return list(session.exec(
        select(OrderLine).where(OrderLine.order_id == order.id, OrderLine.version == order.current_version)
        .order_by(OrderLine.line_no)
    ).all())


def _to_history(order: Order, line: OrderLine) -> HistoryLine:
    return HistoryLine(line.sku, line.qty_base, line.display_qty, line.display_unit, order.id, _aware(order.created_at))


def repeat_last(session: Session, customer_id: str) -> list[HistoryLine]:
    """"Same as last time": lines of the most recent past order. No scoring."""
    orders = past_orders(session, customer_id)
    return [_to_history(orders[0], ln) for ln in order_lines(session, orders[0])] if orders else []


def repeat_usual(session: Session, customer_id: str) -> list[HistoryLine]:
    """"The usual": SKUs in >= 50% of the last N orders; quantity = median past quantity."""
    orders = past_orders(session, customer_id)[:USUAL_LAST_N]
    if not orders:
        return []
    seen: dict[str, list[tuple[Order, OrderLine]]] = {}
    for order in orders:
        for ln in order_lines(session, order):
            seen.setdefault(ln.sku, []).append((order, ln))
    usual = []
    for sku, hits in seen.items():
        if len({o.id for o, _ in hits}) / len(orders) >= USUAL_MIN_SHARE:
            qty = int(median(ln.qty_base for _, ln in hits))
            order, latest = hits[0]
            same_qty = next((ln for _, ln in hits if ln.qty_base == qty), None)
            line = _to_history(order, latest)
            line.qty_base = qty
            if same_qty is not None:
                line.display_qty, line.display_unit = same_qty.display_qty, same_qty.display_unit
            else:  # median between two past quantities: show it in base units
                line.display_qty, line.display_unit = str(qty), ""
            usual.append(line)
    return usual


def history_ref(session: Session, customer_id: str, skus: set[str]) -> HistoryLine | None:
    """Line-level reference ("the X I bought last time"): the most recent purchase of any SKU in
    the matched group, with that order's quantity."""
    for order in past_orders(session, customer_id):
        for ln in order_lines(session, order):
            if ln.sku in skus:
                return _to_history(order, ln)
    return None


def history_shares(session: Session, customer_id: str, skus: list[str], now: datetime | None = None) -> dict[str, float]:
    """Recency-weighted share of each SKU among purchases of its group (weight exp(-λ·days), 30-day half-life).

    Share is relative to the group, so a customer who always buys one rice scores 1.0 for it and 0 for others.
    """
    now = now or datetime.now(timezone.utc)
    lam = math.log(2) / HALF_LIFE_DAYS
    groups = {p.sku: p.group_key or p.sku for p in session.exec(select(Product).where(Product.sku.in_(skus))).all()}
    weight_by_sku: dict[str, float] = {}
    for order in past_orders(session, customer_id):
        w = math.exp(-lam * max(0.0, (now - _aware(order.created_at)).total_seconds() / 86400))
        for ln in order_lines(session, order):
            weight_by_sku[ln.sku] = weight_by_sku.get(ln.sku, 0.0) + w
    if not weight_by_sku:
        return {sku: 0.0 for sku in skus}
    bought_groups = {p.sku: p.group_key or p.sku for p in
                     session.exec(select(Product).where(Product.sku.in_(list(weight_by_sku)))).all()}
    group_total: dict[str, float] = {}
    for sku, w in weight_by_sku.items():
        g = bought_groups.get(sku, sku)
        group_total[g] = group_total.get(g, 0.0) + w
    shares = {}
    for sku in skus:
        total = group_total.get(groups.get(sku, sku), 0.0)
        shares[sku] = weight_by_sku.get(sku, 0.0) / total if total else 0.0
    return shares


def recent_skus(session: Session, customer_id: str, limit: int = 10) -> list[str]:
    out: list[str] = []
    for order in past_orders(session, customer_id):
        for ln in order_lines(session, order):
            if ln.sku not in out:
                out.append(ln.sku)
            if len(out) >= limit:
                return out
    return out
