"""End-to-end checks for stock, ledger and trace exports."""

import asyncio
import csv
from datetime import datetime
import json
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlmodel import Session

from backend.app.config import get_settings
from backend.app.domain import engine
from backend.app.main import app
from backend.app.models import Customer
from backend.app.outputs.exports import export_ledger, export_stock
from backend.app.owner.auth import OwnerSession, require_owner
from backend.app.trace import tracer
from tests.test_domain_edits import RICE_5_NO_EGGS, confirmed_sample
from tests.test_domain_flow import ctx


def test_export_stock_marks_out_of_stock_and_preserves_csv_encoding(seeded_db, monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "outputs_dir", tmp_path)
    workbook_path = export_stock()
    csv_path = export_stock("csv")
    assert workbook_path.parent == csv_path.parent == tmp_path
    assert csv_path.read_bytes().startswith(b"\xef\xbb\xbf")
    with csv_path.open(encoding="utf-8-sig", newline="") as stream:
        records = list(csv.DictReader(stream))
    milk = next(row for row in records if row["SKU"] == "MILK-01")
    assert milk["Status"] == "OUT" and milk["Stock value (Rs)"] == "0.00"
    book = load_workbook(workbook_path, read_only=True, data_only=True)
    try:
        rows = list(book["Stock"].values)
        assert any(row[0] == "MILK-01" and row[7] == "OUT" and row[9] == 0 for row in rows)
    finally:
        book.close()


def test_daily_ledger_reconciles_opening_confirm_reversal_and_repost(seeded_db, monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "outputs_dir", tmp_path)
    customer, order_id = confirmed_sample(seeded_db)
    engine.handle_extraction(ctx(customer, "rice 5 kg kar dein aur anday hata dein"), RICE_5_NO_EGGS)
    day = datetime.now(ZoneInfo(get_settings().timezone)).date()
    path = export_ledger(day)
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        assert book.sheetnames == ["Sales", "Credit ledger", "Summary"]
        credit = [
            row[9] for row in list(book["Credit ledger"].values)[1:]
            if row[2] == order_id or row[6] == "opening"
        ]
        assert credit == [1200, 2650, 1200, 3070]
        sales = [row[8] for row in list(book["Sales"].values)[1:] if row[2] == order_id]
        assert sales == [1450, -1450, 1870]
        net_sales = dict(list(book["Summary"].values)[1:])["Net sales"]
        assert net_sales == 1870
    finally:
        book.close()
    assert export_ledger(day, "csv").read_bytes().startswith(b"\xef\xbb\xbf")


def test_trace_details_and_jsonl_keep_usage_and_scrub_contact(seeded_db, monkeypatch):
    from sqlmodel import select

    monkeypatch.setattr(get_settings(), "pdf_engine", "fpdf2")
    with Session(seeded_db) as session:
        customer = session.exec(select(Customer)).first()
        pid, phone, masked = customer.id, customer.phone_e164, customer.phone_masked
    trace_id = tracer.new_trace("export-usage-test", pid, "sim")

    async def record():
        async with tracer.span(trace_id, "extract_order", "groq", "test") as step:
            step.row.output_json = {"private_contact": phone}
            step.set_usage({"prompt_tokens": 11, "completion_tokens": 8, "total_tokens": 19}, 11, 8, None, None)

    asyncio.run(record())
    tracer.finish_trace(trace_id)
    with TestClient(app) as client:
        assert client.get("/api/traces/export.jsonl").status_code == 401
        assert client.get("/api/exports/stock").status_code == 401
        monkeypatch.setitem(app.dependency_overrides, require_owner, lambda: OwnerSession("owner", 0))
        payload = client.get(f"/api/traces/{trace_id}").json()
        assert payload["trace"]["total_tokens"] == 19 and payload["trace"]["phone_masked"] == masked
        assert payload["spans"][0]["raw_usage_json"]["total_tokens"] == 19
        assert payload["spans"][0]["output_json"]["private_contact"] == "<PHONE>"
        exported = client.get("/api/traces/export.jsonl")
        assert exported.status_code == 200
        rows = [json.loads(line) for line in exported.text.splitlines()]
        assert any(row["trace"]["trace_id"] == trace_id for row in rows)
        assert phone not in exported.text


def test_download_demo_mode_is_opt_in_and_direct_loopback_only(seeded_db, monkeypatch, tmp_path):
    settings = get_settings()
    monkeypatch.setattr(settings, "outputs_dir", tmp_path)
    monkeypatch.setattr(settings, "pdf_engine", "fpdf2")
    monkeypatch.setattr(settings, "demo_admin_enabled", False)
    monkeypatch.setattr(settings, "app_env", "dev")
    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 8120)) as client:
        assert client.get("/api/exports/stock").status_code == 401
        monkeypatch.setattr(settings, "demo_admin_enabled", True)
        assert client.get("/api/exports/stock?format=csv").status_code == 200
        assert client.get("/api/exports/stock", headers={"X-Forwarded-For": "192.0.2.1"}).status_code == 401
    with TestClient(app, base_url="http://localhost", client=("192.0.2.1", 8121)) as client:
        assert client.get("/api/exports/stock").status_code == 401
    with TestClient(app, base_url="https://public.example", client=("127.0.0.1", 8122)) as client:
        assert client.get("/api/exports/stock").status_code == 401
