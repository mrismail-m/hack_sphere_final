"""U1 acceptance: app boots, /health answers, every architecture §3 table exists."""
from sqlalchemy import inspect

from backend.app.db import get_engine

TABLES = {
    "customers", "products", "prices", "bulk_rules", "stock_moves", "orders", "order_versions",
    "order_lines", "ledger_entries", "aliases", "corrections", "conversation_state",
    "pending_questions", "processed_messages", "messages", "decisions", "audit_log",
    "traces", "spans", "settings", "imports",
}


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["db"] == "ok"
    assert body["git_sha"]


def test_all_tables_created(client):
    assert TABLES <= set(inspect(get_engine()).get_table_names())


def test_engine_never_acts_for_unknown_customer(client):
    from datetime import datetime, timezone

    from backend.app.domain.engine import TurnContext, handle_interactive

    ctx = TurnContext("C-nobody", "sim", "t1", "roman_urdu", datetime.now(timezone.utc), "interactive")
    result = handle_interactive(ctx, "q1:yes")
    assert [p.template_key for p in result.replies] == ["sorry_retry"]
