"""Authenticated invoice downloads and HTML previews."""

from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, HTMLResponse

from backend.app.config import get_settings
from backend.app.outputs.exports import export_ledger, export_stock
from backend.app.outputs.invoice import InvoiceNotFound, browser_lifespan, invoice_html, render_invoice
from backend.app.owner.auth import OwnerSession, require_owner

router = APIRouter(prefix="/api", lifespan=browser_lifespan)
Owner = Annotated[OwnerSession, Depends(require_owner)]
Language = Literal["en", "ur"]


@router.get("/invoices/{order_id}/v{version}.pdf")
async def pdf(order_id: str, version: int, owner: Owner, lang: Language = "en") -> FileResponse:
    try:
        result = await render_invoice(order_id, version, lang)
    except InvoiceNotFound:
        raise HTTPException(404, "Invoice not found") from None
    return FileResponse(result, filename=result.name, media_type="application/pdf",
                        headers={"Cache-Control": "no-store"})


@router.get("/invoices/{order_id}/v{version}.html", response_class=HTMLResponse)
def preview(order_id: str, version: int, owner: Owner, lang: Language = "en") -> HTMLResponse:
    try:
        source = invoice_html(order_id, version, lang)
    except InvoiceNotFound:
        raise HTTPException(404, "Invoice not found") from None
    return HTMLResponse(source, headers={"Cache-Control": "no-store"})


Format = Literal["xlsx", "csv"]
_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _export_response(path: Path) -> FileResponse:
    return FileResponse(
        path, filename=path.name, media_type=_XLSX if path.suffix == ".xlsx" else "text/csv",
        headers={"Cache-Control": "no-store"},
    )


@router.get("/exports/stock")
def stock(owner: Owner, format: Format = "xlsx") -> FileResponse:
    return _export_response(export_stock(format))


@router.get("/exports/ledger")
def ledger(owner: Owner, day: date | None = None, format: Format = "xlsx") -> FileResponse:
    shop_day = day or datetime.now(ZoneInfo(get_settings().timezone)).date()
    return _export_response(export_ledger(shop_day, format))
