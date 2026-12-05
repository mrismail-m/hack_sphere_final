"""Dashboard read models (agents.md §4.3). Money stays in paisa; the UI formats it.

get_board is real (U6). The other queries return empty shapes until U9.
"""
from datetime import date

from sqlmodel import Session, select

from backend.app.db import get_engine
from backend.app.models import Customer, Decision, Order, OrderVersion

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


def get_order_detail(order_id: str) -> dict:
    return {"order_id": order_id, "versions": [], "lines": [], "messages": [], "stock_moves": [], "ledger": []}


def list_decisions(status: str = "open") -> list[dict]:
    return []


def get_stock() -> list[dict]:
    return []


def get_daily_summary(day: date) -> dict:
    return {"day": day.isoformat(), "sales_paisa": 0, "credit_paisa": 0, "cash_paisa": 0,
            "by_status": {}, "top_items": [], "tokens_by_provider": {}}
