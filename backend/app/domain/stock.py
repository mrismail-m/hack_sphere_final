"""Stock: availability is the sum of append-only stock moves (arch §9.1, D-011).

Deducted at confirmation; edits move only the per-SKU delta; cancel reverses; packed/delivered move nothing.
"""
from collections import defaultdict

from sqlalchemy import func
from sqlmodel import Session, select

from backend.app.models import Product, StockMove


def available_base(session: Session, sku: str) -> int:
    total = session.exec(select(func.coalesce(func.sum(StockMove.delta_base), 0)).where(StockMove.sku == sku)).one()
    return int(total)


def shortfall(session: Session, sku: str, qty_base: int) -> int:
    """How much is missing to fulfil qty_base (0 = enough)."""
    return max(0, qty_base - available_base(session, sku))


def _totals(lines: list[tuple[str, int]]) -> dict[str, int]:
    out: dict[str, int] = defaultdict(int)
    for sku, qty in lines:
        out[sku] += qty
    return dict(out)


def missing_for(session: Session, lines: list[tuple[str, int]]) -> dict[str, int]:
    """SKU -> shortfall for the whole basket (several lines of one SKU add up)."""
    return {sku: short for sku, qty in _totals(lines).items() if (short := shortfall(session, sku, qty))}


def add_move(session: Session, sku: str, delta: int, reason: str, order_id: str | None = None,
             version: int | None = None, actor: str = "system") -> None:
    if delta:
        session.add(StockMove(sku=sku, delta_base=delta, reason=reason, order_id=order_id, version=version,
                              actor=actor))


def confirm_moves(session: Session, order_id: str, version: int, lines: list[tuple[str, int]],
                  actor: str = "system") -> None:
    for sku, qty in _totals(lines).items():
        add_move(session, sku, -qty, "order_confirm", order_id, version, actor)


def edit_moves(session: Session, order_id: str, version: int, old: list[tuple[str, int]],
               new: list[tuple[str, int]], actor: str = "system") -> dict[str, int]:
    """One `order_edit` move per changed SKU (delta = old - new). Returns the deltas."""
    before, after = _totals(old), _totals(new)
    deltas = {sku: before.get(sku, 0) - after.get(sku, 0) for sku in before.keys() | after.keys()}
    for sku, delta in deltas.items():
        add_move(session, sku, delta, "order_edit", order_id, version, actor)
    return {sku: d for sku, d in deltas.items() if d}


def edit_shortfall(session: Session, old: list[tuple[str, int]], new: list[tuple[str, int]]) -> dict[str, int]:
    """Increases an edit asks for that stock cannot cover."""
    before, after = _totals(old), _totals(new)
    out = {}
    for sku, qty in after.items():
        extra = qty - before.get(sku, 0)
        if extra > 0 and (short := shortfall(session, sku, extra)):
            out[sku] = short
    return out


def cancel_moves(session: Session, order_id: str, version: int, lines: list[tuple[str, int]],
                 actor: str = "system") -> None:
    for sku, qty in _totals(lines).items():
        add_move(session, sku, qty, "order_cancel", order_id, version, actor)


def stock_status(session: Session, product: Product) -> str:
    available = available_base(session, product.sku)
    if available <= 0:
        return "OUT"
    return "LOW" if available <= product.reorder_level_base else "OK"
