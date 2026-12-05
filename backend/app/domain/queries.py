"""Dashboard read models (agents.md §4.3). Plain dicts ready for JSON; money stays in paisa (the UI formats it),
quantities in base units plus a display string. Phones only ever appear masked.
"""
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone

from sqlmodel import Session, select

from backend.app.db import get_engine
from backend.app.domain.ledger import balance_paisa
from backend.app.domain.pricing import current_price_paisa
from backend.app.domain.stock import available_base, stock_status
from backend.app.domain.versions import PKT, lines_of
from backend.app.models import (
    Customer, Decision, LedgerEntry, Message, Order, OrderVersion, Product, Span, StockMove,
)

# D-015 (open, default mapping from architecture §5.2): board column -> internal states and badge.
BOARD = {
    "new": {"confirmed": "Ready to pack", "draft": "Receiving"},
    "needs_clarification": {"needs_clarification": "Waiting for customer", "awaiting_confirmation": "Awaiting yes",
                            "owner_review": "Needs your decision"},
    "packed": {"packed": "Packed", "out_for_delivery": "Out for delivery"},
    "delivered": {"delivered": "Delivered"},
}
BOARD_COLUMNS = tuple(BOARD)


def get_board() -> dict:
    """Cards per column, newest first. Closed orders (cancelled/rejected) and imported history are left out."""
    columns: dict[str, list[dict]] = {col: [] for col in BOARD}
    state_to_col = {state: col for col, states in BOARD.items() for state in states}
    with Session(get_engine()) as s:
        orders = s.exec(select(Order).where(Order.status.in_(list(state_to_col)), Order.channel != "import")
                        .order_by(Order.updated_at.desc())).all()
        open_decisions = {d.order_id for d in s.exec(select(Decision).where(Decision.status == "open")).all()}
        for o in orders:
            c = s.get(Customer, o.customer_id)
            v = s.get(OrderVersion, (o.id, o.current_version)) if o.current_version else None
            col = state_to_col[o.status]
            columns[col].append({
                "order_id": o.id,
                "status": o.status,
                "badge": BOARD[col][o.status],
                "needs_decision": o.id in open_decisions,
                "customer_id": o.customer_id,
                "customer_name": c.name if c else None,
                "phone_masked": c.phone_masked if c else None,
                "version": o.current_version,
                "total_paisa": v.total_paisa if v else None,
                "payment_mode": o.payment_mode,
                "flags": o.flags or [],
                "channel": o.channel,
                "created_at": o.created_at.isoformat(),
                "updated_at": o.updated_at.isoformat(),
            })
    return columns


def _iso(dt: datetime | date | None) -> str | None:
    return dt.isoformat() if dt else None


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _qty_display(product: Product | None, qty_base: int) -> str:
    if product is None:
        return str(qty_base)
    per = product.base_per_sale_unit
    if qty_base % per == 0:
        return f"{qty_base // per} {product.sale_unit}"
    return f"{qty_base} {product.base_unit}"


def _lines(s: Session, order_id: str, version: int) -> list[dict]:
    out = []
    for ln in lines_of(s, order_id, version):
        p = s.get(Product, ln.sku)
        out.append({"line_no": ln.line_no, "sku": ln.sku, "name": p.name_en if p else ln.sku,
                    "name_ur": p.name_ur if p else None, "qty_base": ln.qty_base,
                    "qty_display": f"{ln.display_qty} {ln.display_unit}".strip(),
                    "unit_price_paisa": ln.unit_price_paisa, "pricing_rule": ln.pricing_rule,
                    "line_total_paisa": ln.line_total_paisa, "match_method": ln.match_method,
                    "match_score": ln.match_score, "substituted_from_sku": ln.substituted_from_sku,
                    "source_text": ln.source_text})
    return out


def _customer(s: Session, customer_id: str | None) -> dict | None:
    c = s.get(Customer, customer_id) if customer_id else None
    if c is None:
        return None
    return {"customer_id": c.id, "name": c.name, "phone_masked": c.phone_masked, "type": c.customer_type,
            "credit_limit_paisa": c.credit_limit_paisa, "balance_paisa": balance_paisa(s, c.id),
            "completed_orders": c.completed_orders}


def _messages(s: Session, customer_id: str, limit: int = 20) -> list[dict]:
    rows = s.exec(select(Message).where(Message.customer_id == customer_id)
                  .order_by(Message.created_at.desc(), Message.id.desc()).limit(limit)).all()
    return [{"direction": m.direction, "type": m.type, "text": m.text_redacted, "channel": m.channel,
             "created_at": _iso(m.created_at)} for m in reversed(rows)]


def get_order_detail(order_id: str) -> dict:
    """Versions (with locked lines and the per-SKU diff), current lines, chat, stock moves, ledger, decisions."""
    with Session(get_engine()) as s:
        o = s.get(Order, order_id)
        if o is None:
            return {}
        versions = s.exec(select(OrderVersion).where(OrderVersion.order_id == order_id)
                          .order_by(OrderVersion.version)).all()
        return {
            "order_id": o.id, "status": o.status, "current_version": o.current_version,
            "payment_mode": o.payment_mode, "delivery_date": _iso(o.delivery_date), "channel": o.channel,
            "flags": o.flags or [], "created_at": _iso(o.created_at), "updated_at": _iso(o.updated_at),
            "customer": _customer(s, o.customer_id),
            "lines": _lines(s, o.id, o.current_version),
            "versions": [{"version": v.version, "reason": v.reason, "total_paisa": v.total_paisa,
                          "delivery_date": _iso(v.delivery_date), "diff": v.diff_json or {},
                          "pdf_en_path": v.pdf_en_path, "pdf_ur_path": v.pdf_ur_path, "created_by": v.created_by,
                          "created_at": _iso(v.created_at), "lines": _lines(s, o.id, v.version)}
                         for v in versions],
            "messages": _messages(s, o.customer_id),
            "stock_moves": [{"sku": m.sku, "delta_base": m.delta_base, "reason": m.reason, "version": m.version,
                             "created_at": _iso(m.created_at)}
                            for m in s.exec(select(StockMove).where(StockMove.order_id == o.id)
                                            .order_by(StockMove.id)).all()],
            "ledger": [{"txn_id": e.txn_id, "account": e.account, "direction": e.direction,
                        "amount_paisa": e.amount_paisa, "kind": e.kind, "version": e.version,
                        "created_at": _iso(e.created_at)}
                       for e in s.exec(select(LedgerEntry).where(LedgerEntry.order_id == o.id)
                                       .order_by(LedgerEntry.id)).all()],
            "decisions": [{"decision_id": d.id, "kind": d.kind, "status": d.status, "created_at": _iso(d.created_at)}
                          for d in s.exec(select(Decision).where(Decision.order_id == o.id)).all()],
        }


def list_decisions(status: str = "open") -> list[dict]:
    """The owner's queue, oldest first: flags, redacted summary, proposed action, the draft/order and chat."""
    with Session(get_engine()) as s:
        rows = s.exec(select(Decision).where(Decision.status == status)
                      .order_by(Decision.created_at, Decision.id)).all()
        out = []
        for d in rows:
            o = s.get(Order, d.order_id) if d.order_id else None
            order = None
            if o is not None:
                version = o.current_version
                lines = _lines(s, o.id, version)
                order = {"order_id": o.id, "status": o.status, "version": version, "lines": lines,
                         "total_paisa": sum(ln["line_total_paisa"] for ln in lines),
                         "payment_mode": o.payment_mode, "delivery_date": _iso(o.delivery_date)}
            out.append({"decision_id": d.id, "kind": d.kind, "flags": d.flags or [d.kind], "status": d.status,
                        "summary": d.summary_redacted, "proposed_action": d.proposed_action_json or {},
                        "resolution": d.resolution_json or {}, "created_at": _iso(d.created_at),
                        "resolved_at": _iso(d.resolved_at), "customer": _customer(s, d.customer_id),
                        "order": order,
                        "transcript": _messages(s, d.customer_id, 10) if d.customer_id else []})
        return out


def get_stock() -> list[dict]:
    """Every active product with live availability (sum of stock moves) and OK / LOW / OUT."""
    with Session(get_engine()) as s:
        out = []
        for p in s.exec(select(Product).where(Product.active == True).order_by(Product.sku)).all():  # noqa: E712
            available = available_base(s, p.sku)
            out.append({"sku": p.sku, "name": p.name_en, "name_ur": p.name_ur, "sale_unit": p.sale_unit,
                        "base_unit": p.base_unit, "available_base": available,
                        "available_display": _qty_display(p, max(available, 0)),
                        "reorder_level_base": p.reorder_level_base, "status": stock_status(s, p),
                        "price_paisa": current_price_paisa(s, p.sku), "group_key": p.group_key})
        return out


def _day_bounds(day: date) -> tuple[datetime, datetime]:
    """Shop day (Asia/Karachi) as a UTC range."""
    start = datetime.combine(day, time(0, 0), tzinfo=PKT).astimezone(timezone.utc)
    return start, start + timedelta(days=1)


def get_daily_summary(day: date) -> dict:
    """Sales and credit for orders confirmed that shop day (current version totals), status counts,
    top items, owner decisions and real token usage per provider (only reported counts, D-010)."""
    start, end = _day_bounds(day)
    with Session(get_engine()) as s:
        def in_day(dt: datetime | None) -> bool:
            return dt is not None and start <= _aware(dt) < end

        sales = credit = cash = 0
        by_status: dict[str, int] = defaultdict(int)
        items: dict[str, int] = defaultdict(int)
        confirmed_ids = []
        for o in s.exec(select(Order).where(Order.channel != "import")).all():
            if in_day(o.created_at):
                by_status[o.status] += 1
            v1 = s.get(OrderVersion, (o.id, 1))
            if v1 is None or not in_day(v1.created_at) or o.status in ("cancelled", "rejected"):
                continue
            confirmed_ids.append(o.id)
            current = s.get(OrderVersion, (o.id, o.current_version))
            total = current.total_paisa if current else 0
            sales += total
            if (o.payment_mode or "credit") == "credit":
                credit += total
            else:
                cash += total
            for ln in lines_of(s, o.id, o.current_version):
                items[ln.sku] += ln.qty_base
        top = []
        for sku, qty in sorted(items.items(), key=lambda kv: -kv[1])[:5]:
            p = s.get(Product, sku)
            top.append({"sku": sku, "name": p.name_en if p else sku, "qty_base": qty,
                        "qty_display": _qty_display(p, qty)})
        tokens: dict[str, dict] = {}
        for sp in s.exec(select(Span).where(Span.provider != "code")).all():
            if not in_day(sp.started_at):
                continue
            t = tokens.setdefault(sp.provider, {"calls": 0, "input_tokens": 0, "output_tokens": 0,
                                                "total_tokens": 0, "not_reported_calls": 0})
            t["calls"] += 1
            if sp.tokens_reported:
                t["input_tokens"] += sp.input_tokens or 0
                t["output_tokens"] += sp.output_tokens or 0
                t["total_tokens"] += sp.total_tokens or 0
            else:
                t["not_reported_calls"] += 1
        decisions = [d for d in s.exec(select(Decision)).all() if in_day(d.created_at)]
        return {"day": day.isoformat(), "orders_confirmed": len(confirmed_ids), "sales_paisa": sales,
                "credit_paisa": credit, "cash_paisa": cash, "by_status": dict(by_status), "top_items": top,
                "decisions_created": len(decisions),
                "decisions_open": sum(1 for d in decisions if d.status == "open"),
                "tokens_by_provider": tokens}
