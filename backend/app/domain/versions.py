"""Order versions: v0 is the mutable draft; v>=1 are immutable snapshots with locked prices (arch §3, §9.1)."""
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session, delete, select

from backend.app.domain.pricing import price_order
from backend.app.models import OrderLine, OrderVersion
from backend.app.models.common import utcnow


def lines_of(session: Session, order_id: str, version: int) -> list[OrderLine]:
    return list(session.exec(
        select(OrderLine).where(OrderLine.order_id == order_id, OrderLine.version == version)
        .order_by(OrderLine.line_no)
    ).all())


def reprice_draft(session: Session, order_id: str) -> int:
    """Re-price every v0 line at today's prices (bulk over SKU totals). Returns the total in paisa."""
    lines = lines_of(session, order_id, 0)
    priced, total = price_order(session, [(ln.sku, ln.qty_base) for ln in lines])
    for ln, pl in zip(lines, priced):
        ln.unit_price_paisa, ln.pricing_rule, ln.line_total_paisa = pl.unit_price_paisa, pl.pricing_rule, \
            pl.line_total_paisa
        session.add(ln)
    return total


def next_line_no(session: Session, order_id: str, version: int = 0) -> int:
    return max((ln.line_no for ln in lines_of(session, order_id, version)), default=0) + 1


def snapshot(session: Session, order_id: str, from_version: int, to_version: int, reason: str,
             created_by: str, diff: dict[str, Any] | None = None) -> OrderVersion:
    """Copy lines of `from_version` into a new immutable version with prices locked now."""
    now = utcnow()
    src = lines_of(session, order_id, from_version)
    total = 0
    for ln in src:
        session.add(OrderLine(**{**ln.model_dump(), "version": to_version, "price_locked_at": now}))
        total += ln.line_total_paisa
    v = OrderVersion(order_id=order_id, version=to_version, reason=reason, subtotal_paisa=total,
                     total_paisa=total, diff_json=diff or {}, created_by=created_by, created_at=now)
    session.add(v)
    return v


def clear_draft(session: Session, order_id: str) -> None:
    session.exec(delete(OrderLine).where(OrderLine.order_id == order_id, OrderLine.version == 0))


@dataclass
class SkuDiff:
    changed: list[dict]
    removed: list[dict]
    added: list[dict]
    unchanged: list[dict]


def diff_lines(old: list[OrderLine], new: list[OrderLine]) -> SkuDiff:
    """Per-SKU diff between two versions (U8 uses it for v2 messages and the highlighted invoice)."""
    def by_sku(lines: list[OrderLine]) -> dict[str, OrderLine]:
        return {ln.sku: ln for ln in lines}

    before, after = by_sku(old), by_sku(new)
    d = SkuDiff([], [], [], [])
    for sku, ln in after.items():
        row = {"sku": sku, "qty_base": ln.qty_base, "line_total": ln.line_total_paisa}
        if sku not in before:
            d.added.append(row)
        elif before[sku].qty_base != ln.qty_base or before[sku].line_total_paisa != ln.line_total_paisa:
            d.changed.append({**row, "qty_base_before": before[sku].qty_base,
                              "line_total_before": before[sku].line_total_paisa})
        else:
            d.unchanged.append(row)
    for sku, ln in before.items():
        if sku not in after:
            d.removed.append({"sku": sku, "qty_base": ln.qty_base, "line_total": ln.line_total_paisa})
    return d
