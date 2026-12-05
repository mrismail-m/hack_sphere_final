"""Create versioned, bilingual invoice files from confirmed order data."""

from __future__ import annotations

import asyncio
from base64 import b64encode
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC
from functools import lru_cache
import logging
from pathlib import Path
import re
import tempfile
from typing import Any
from zoneinfo import ZoneInfo

from fpdf import FPDF
from jinja2 import Environment, FileSystemLoader, select_autoescape
from playwright.async_api import Browser, Error, Playwright, async_playwright
from sqlmodel import Session, select

from backend.app.config import REPO_ROOT, get_settings
from backend.app.db import get_engine
from backend.app.domain.versions import lines_of
from backend.app.models import Customer, LedgerEntry, Order, OrderVersion, Product
from backend.app.replies.templates import money

log = logging.getLogger(__name__)
_FONTS = REPO_ROOT / "static" / "fonts"
_TEMPLATES = Environment(
    loader=FileSystemLoader(Path(__file__).with_name("templates")),
    autoescape=select_autoescape(["html"]),
)
_WARM: dict[asyncio.AbstractEventLoop, asyncio.Task[tuple[Playwright, Browser]]] = {}
_ORDER_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
_LABELS = {
    "en": {"invoice": "Invoice", "date": "Issued", "customer": "Customer", "delivery": "Delivery",
           "item": "Item", "quantity": "Qty", "unit_price": "Unit price", "line": "Amount", "subtotal": "Subtotal",
           "discount": "Discount", "total": "Invoice total", "credit": "Credit balance", "limit": "Limit",
           "payment": "Payment", "cash": "Cash", "credit_mode": "Credit", "updated": "Changes from v",
           "added": "Added", "removed": "Removed", "changed": "Changed", "delta": "Total change",
           "build": "Build", "rounding": "Line rounding: nearest Rs 1, half up."},
    "ur": {"invoice": "رسید", "date": "تاریخ اجرا", "customer": "گاہک", "delivery": "ترسیل",
           "item": "آئٹم", "quantity": "مقدار", "unit_price": "فی اکائی قیمت", "line": "رقم", "subtotal": "ذیلی کل",
           "discount": "رعایت", "total": "کل رقم", "credit": "ادھار کا بقایا", "limit": "حد",
           "payment": "ادائیگی", "cash": "نقد", "credit_mode": "ادھار", "updated": "پچھلے ورژن کی تبدیلیاں",
           "added": "شامل", "removed": "حذف", "changed": "تبدیل", "delta": "کل رقم میں تبدیلی",
           "build": "ورژن", "rounding": "ہر سطر کی رقم قریبی پورے روپے تک گول کی گئی ہے۔"},
}


class InvoiceNotFound(LookupError):
    """An immutable version with this identifier does not exist."""


def _validate(order_id: str, version: int, lang: str) -> None:
    if not _ORDER_ID.fullmatch(order_id) or version < 1 or lang not in _LABELS:
        raise InvoiceNotFound("Invoice not found")


def _credit(session: Session, order: Order, version: int) -> tuple[int, int] | None:
    if order.payment_mode != "credit":
        return None
    entries = session.exec(
        select(LedgerEntry).where(
            LedgerEntry.customer_id == order.customer_id, LedgerEntry.account == "AR",
        ).order_by(LedgerEntry.id)
    ).all()
    balance = 0
    before_transaction = 0
    transaction = None
    for entry in entries:
        if entry.txn_id != transaction:
            transaction = entry.txn_id
            before_transaction = balance
        signed = entry.amount_paisa if entry.direction == "debit" else -entry.amount_paisa
        if (entry.order_id, entry.version, entry.kind) == (order.id, version, "credit_sale"):
            return before_transaction, balance + signed
        balance += signed
    return None


def invoice_context(order_id: str, version: int, lang: str) -> dict[str, Any]:
    from backend.app.main import git_sha

    _validate(order_id, version, lang)
    settings = get_settings()
    labels = _LABELS[lang]
    with Session(get_engine()) as session:
        order = session.get(Order, order_id)
        record = session.get(OrderVersion, (order_id, version))
        if order is None or record is None:
            raise InvoiceNotFound("Invoice not found")
        customer = session.get(Customer, order.customer_id)
        snapshot = lines_of(session, order_id, version)
        diff = record.diff_json or {}
        changes = {row["sku"]: action for action in ("added", "changed") for row in diff.get(action, [])}
        rows = []
        for line in snapshot:
            product = session.get(Product, line.sku)
            name = (product.name_ur if lang == "ur" and product else None) or (product.name_en if product else line.sku)
            rows.append({
                "name": name, "sku": line.sku, "quantity": f"{line.display_qty} {line.display_unit}",
                "unit_price": money(line.unit_price_paisa), "amount": money(line.line_total_paisa),
                "status": changes.get(line.sku), "rule": line.pricing_rule if line.pricing_rule.startswith("bulk") else None,
            })
        summary = []
        for action in ("removed", "changed", "added"):
            for row in diff.get(action, []):
                product = session.get(Product, row["sku"])
                name = (product.name_ur if lang == "ur" and product else None) or row.get("name", row["sku"])
                summary.append({
                    "name": name, "status": action, "label": labels[action], "quantity": row.get("qty_display"),
                    "amount": money(row["line_total"]), "before_qty": row.get("qty_before"),
                    "before_amount": money(row["line_total_before"]) if row.get("line_total_before") is not None else None,
                })
        previous = session.get(OrderVersion, (order_id, version - 1)) if version > 1 else None
        credit = _credit(session, order, version)
        issued = record.created_at
        if issued.tzinfo is None:
            issued = issued.replace(tzinfo=UTC)
        delta = record.total_paisa - previous.total_paisa if previous else None
        return {
            "lang": lang, "dir": "rtl" if lang == "ur" else "ltr", "labels": labels,
            "shop": settings.shop_name, "order_id": order_id, "version": version, "rows": rows,
            "date": issued.astimezone(ZoneInfo(settings.timezone)).strftime("%Y-%m-%d %H:%M"),
            "delivery": record.delivery_date.isoformat() if record.delivery_date else None,
            "customer": customer.name if customer else None, "phone": customer.phone_masked if customer else None,
            "subtotal": money(record.subtotal_paisa), "discount": money(record.discount_paisa) if record.discount_paisa else None,
            "total": money(record.total_paisa), "changes": summary, "previous": previous.version if previous else None,
            "delta": (("+" if delta > 0 else "") + money(delta)) if delta is not None else None,
            "credit": [money(amount) for amount in credit] if credit is not None else None,
            "limit": money(customer.credit_limit_paisa) if customer and credit is not None else None,
            "payment": labels["cash"] if order.payment_mode == "cash" else
                       labels["credit_mode"] if order.payment_mode == "credit" else None,
            "build": git_sha(), "show_rounding": settings.round_line_to == 100,
        }


@lru_cache(maxsize=2)
def _font_data(name: str) -> str:
    return b64encode((_FONTS / f"{name}.ttf").read_bytes()).decode("ascii")


def _html(context: dict[str, Any]) -> str:
    fonts = {
        "nastaliq": _font_data("NotoNastaliqUrdu"),
        "naskh": _font_data("NotoNaskhArabic"),
    } if context["lang"] == "ur" else None
    return _TEMPLATES.get_template("invoice.html").render(context, fonts=fonts)


def invoice_html(order_id: str, version: int, lang: str) -> str:
    return _html(invoice_context(order_id, version, lang))


async def _start_browser() -> tuple[Playwright, Browser]:
    playwright = await async_playwright().start()
    try:
        try:
            browser = await playwright.chromium.launch(headless=True, timeout=6000)
        except Error:
            browser = await playwright.chromium.launch(channel="msedge", headless=True, timeout=6000)
        return playwright, browser
    except (Error, OSError):
        await playwright.stop()
        raise


@asynccontextmanager
async def browser_lifespan(_app) -> AsyncIterator[None]:
    if get_settings().pdf_engine == "fpdf2":
        yield
        return
    loop = asyncio.get_running_loop()
    task = asyncio.create_task(_start_browser())
    _WARM[loop] = task
    try:
        yield
    finally:
        _WARM.pop(loop, None)
        try:
            playwright, browser = await task
        except (Error, OSError, NotImplementedError):
            pass
        else:
            await browser.close()
            await playwright.stop()


async def _chromium(html: str) -> bytes:
    warm = _WARM.get(asyncio.get_running_loop())
    playwright, browser = await (asyncio.shield(warm) if warm else _start_browser())
    try:
        page = await browser.new_page()
        try:
            await page.set_content(html, wait_until="load", timeout=10000)
            await page.evaluate("document.fonts.ready")
            return await page.pdf(format="A4", print_background=True, prefer_css_page_size=True)
        finally:
            await page.close()
    finally:
        if not warm:
            await browser.close()
            await playwright.stop()


def _fallback(context: dict[str, Any]) -> bytes:
    labels = context["labels"]
    urdu = context["lang"] == "ur"
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    alignment = "R" if urdu else "L"
    if urdu:
        pdf.add_font("Naskh", fname=str(_FONTS / "NotoNaskhArabic.ttf"))
        pdf.set_font("Naskh", size=13)
        pdf.set_text_shaping(True, direction="rtl", language="urd")
    else:
        pdf.set_font("Helvetica", size=12)

    def line(text: str) -> None:
        pdf.multi_cell(0, 8, text=text, align=alignment, new_x="LMARGIN", new_y="NEXT")

    pdf.set_font_size(22)
    line(f"{labels['invoice']} {context['order_id']} / v{context['version']}")
    pdf.set_font_size(12 if not urdu else 13)
    line(f"{context['shop']}  |  {labels['date']} {context['date']}")
    if context["customer"] or context["phone"]:
        line(f"{labels['customer']}  {' '.join(filter(None, (context['customer'], context['phone'])))}")
    if context["delivery"]:
        line(f"{labels['delivery']}  {context['delivery']}")
    pdf.ln(3)
    for item in context["rows"]:
        line(f"{item['name']}  |  {item['quantity']}  |  {item['amount']}")
    pdf.ln(3)
    if context["previous"] is not None:
        for change in context["changes"]:
            line(f"{change['label']}  |  {change['name']}  |  {change['amount']}")
        line(f"{labels['delta']}  {context['delta']}")
    line(f"{labels['total']}  {context['total']}")
    if context["credit"]:
        line(f"{labels['credit']}  {' / '.join(context['credit'])}")
    if context["show_rounding"]:
        line(labels["rounding"])
    return bytes(pdf.output())


def _save_path(order_id: str, version: int, lang: str, filename: str) -> None:
    with Session(get_engine()) as session:
        record = session.get(OrderVersion, (order_id, version))
        if record is not None:
            setattr(record, f"pdf_{lang}_path", filename)
            session.add(record)
            session.commit()


async def render_invoice(order_id: str, version: int, lang: str) -> Path:
    context = invoice_context(order_id, version, lang)
    settings = get_settings()
    directory = settings.path(settings.outputs_dir)
    path = directory / f"INV-{order_id}-v{version}-{lang}.pdf"
    if path.is_file():
        _save_path(order_id, version, lang, path.name)
        return path

    data = None
    if settings.pdf_engine != "fpdf2":
        try:
            data = await _chromium(_html(context))
        except (Error, OSError, NotImplementedError):
            log.warning("Browser PDF renderer unavailable. Using PDF fallback.")
    if data is None:
        data = await asyncio.to_thread(_fallback, context)
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=directory, suffix=".pdf.tmp", delete=False) as temporary:
        temporary.write(data)
        pending = Path(temporary.name)
    try:
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)
    _save_path(order_id, version, lang, path.name)
    return path
