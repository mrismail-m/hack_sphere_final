"""Check invoice snapshots, bilingual output and owner-only downloads."""

import asyncio

from fastapi.testclient import TestClient
from sqlmodel import Session

from backend.app.config import get_settings
from backend.app.domain import engine
from backend.app.main import app
from backend.app.models import OrderVersion
from backend.app.outputs.invoice import invoice_context, invoice_html, render_invoice
from backend.app.owner.auth import OwnerSession, require_owner
from tests.test_domain_edits import RICE_5_NO_EGGS, confirmed_sample
from tests.test_domain_flow import ctx


def sample_versions(db):
    customer, order = confirmed_sample(db)
    engine.handle_extraction(ctx(customer, "rice 5 kg kar dein aur anday hata dein"), RICE_5_NO_EGGS)
    return order


def test_invoice_uses_locked_totals_and_ledger_balances(seeded_db):
    order = sample_versions(seeded_db)
    initial = invoice_context(order, 1, "en")
    revised = invoice_context(order, 2, "ur")
    assert initial["total"] == "Rs 1,450"
    assert initial["credit"] == ["Rs 1,200", "Rs 2,650"]
    assert revised["total"] == "Rs 1,870"
    assert revised["delta"] == "+Rs 420"
    assert revised["credit"] == ["Rs 2,650", "Rs 3,070"]
    assert revised["dir"] == "rtl"
    assert {item["status"] for item in revised["changes"]} == {"removed", "changed"}
    html = invoice_html(order, 2, "ur")
    assert '<html lang="ur" dir="rtl">' in html and "Nastaliq" in html
    assert '<div class="change removed">' in html and '<div class="change changed">' in html


def test_fallback_writes_both_languages_for_both_versions(seeded_db, monkeypatch, tmp_path):
    order = sample_versions(seeded_db)
    monkeypatch.setattr(get_settings(), "outputs_dir", tmp_path)
    monkeypatch.setattr(get_settings(), "pdf_engine", "fpdf2")
    async def generate():
        for version in (1, 2):
            for lang in ("en", "ur"):
                path = await render_invoice(order, version, lang)
                assert path.name == f"INV-{order}-v{version}-{lang}.pdf"
                assert path.parent == tmp_path
                assert path.read_bytes().startswith(b"%PDF")
    asyncio.run(generate())
    assert len(list(tmp_path.iterdir())) == 4
    with Session(seeded_db) as session:
        current = session.get(OrderVersion, (order, 2))
        assert current.pdf_en_path == f"INV-{order}-v2-en.pdf"
        assert current.pdf_ur_path == f"INV-{order}-v2-ur.pdf"


def test_invoice_routes_require_owner_session(seeded_db, monkeypatch, tmp_path):
    order = sample_versions(seeded_db)
    monkeypatch.setattr(get_settings(), "outputs_dir", tmp_path)
    monkeypatch.setattr(get_settings(), "pdf_engine", "fpdf2")
    with TestClient(app) as client:
        assert client.get(f"/api/invoices/{order}/v1.pdf").status_code == 401
        monkeypatch.setitem(app.dependency_overrides, require_owner, lambda: OwnerSession("owner", 0))
        response = client.get(f"/api/invoices/{order}/v1.pdf?lang=ur")
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/pdf"
        assert response.content.startswith(b"%PDF")
        preview = client.get(f"/api/invoices/{order}/v2.html?lang=en")
        assert preview.status_code == 200 and "Rs 1,870" in preview.text
        assert client.get(f"/api/invoices/{order}/v99.pdf").status_code == 404
