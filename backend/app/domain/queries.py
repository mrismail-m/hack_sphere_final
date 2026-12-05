"""Dashboard read models (agents.md §4.3). U1 stub: empty structures; real queries land in U6/U9.

Money stays in paisa; the UI formats it.
"""
from datetime import date

# D-015 (open): board columns; default mapping from architecture §5.2.
BOARD_COLUMNS = ("new", "needs_clarification", "packed", "delivered")


def get_board() -> dict:
    return {col: [] for col in BOARD_COLUMNS}


def get_order_detail(order_id: str) -> dict:
    return {"order_id": order_id, "versions": [], "lines": [], "messages": [], "stock_moves": [], "ledger": []}


def list_decisions(status: str = "open") -> list[dict]:
    return []


def get_stock() -> list[dict]:
    return []


def get_daily_summary(day: date) -> dict:
    return {"day": day.isoformat(), "sales_paisa": 0, "credit_paisa": 0, "cash_paisa": 0,
            "by_status": {}, "top_items": [], "tokens_by_provider": {}}
