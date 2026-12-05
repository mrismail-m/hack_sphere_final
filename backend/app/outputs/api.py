"""Authenticated invoice downloads and HTML previews."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, HTMLResponse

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
