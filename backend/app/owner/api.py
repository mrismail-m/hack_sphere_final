"""Owner dashboard REST API (no auth gating per user request)."""
from __future__ import annotations

from dataclasses import asdict, is_dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlmodel import Session, select

from backend.app.config import get_settings
from backend.app.db import db_ok, get_engine
from backend.app.domain import engine, queries
from backend.app.domain.contracts import DomainEvent
from backend.app.events.sse import publish
from backend.app.importer.loader import import_file, reset_demo
from backend.app.main import git_dirty, git_sha
from backend.app.models import (
    Customer,
    Decision,
    LedgerEntry,
    Message,
    Order,
    OrderLine,
    OrderVersion,
    Price,
    Product,
    Span,
    StockMove,
    Trace,
)

router = APIRouter(prefix="/api/owner", tags=["owner"])

_ALLOWED_IMPORT_KINDS = {"products", "stock", "prices", "customers", "order_history"}


class StatusUpdateBody(BaseModel):
    status: Literal["packed", "out_for_delivery", "delivered"]


class RejectBody(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class CorrectBody(BaseModel):
    correction: dict[str, Any] = Field(default_factory=dict)


class ReplyBody(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


def _serialize(obj: Any) -> Any:
    if is_dataclass(obj):
        return asdict(obj)
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json")
    return obj


def _publish_result(result: Any) -> None:
    for event in getattr(result, "events", []) or []:
        publish(event)


@router.get("/board")
async def get_board() -> dict[str, Any]:
    columns = queries.get_board()
    all_cards = [card for cards in columns.values() for card in cards]
    if all_cards:
        with Session(get_engine()) as s:
            products = {p.sku: p.name_en for p in s.exec(select(Product)).all()}
            for card in all_cards:
                lines = s.exec(
                    select(OrderLine)
                    .where(
                        OrderLine.order_id == card["order_id"],
                        OrderLine.version == card.get("version", 0),
                    )
                    .order_by(OrderLine.line_no.asc())
                ).all()
                if lines:
                    card["items_summary"] = ", ".join(
                        f"{ln.display_qty} {ln.display_unit} {products.get(ln.sku, ln.sku)}".strip()
                        for ln in lines
                    )
                    if card.get("total_paisa") is None:
                        card["total_paisa"] = sum(ln.line_total_paisa for ln in lines)
    return {"columns": columns}


@router.post("/orders/{order_id}/status")
async def update_order_status(order_id: str, body: StatusUpdateBody) -> dict[str, Any]:
    result = engine.set_order_status(order_id, body.status, actor="owner")
    if "ORDER_NOT_FOUND" in result.flags:
        raise HTTPException(status_code=404, detail="Order not found")
    if "ILLEGAL_TRANSITION" in result.flags:
        raise HTTPException(status_code=409, detail="Order status changed or this move is unavailable")
    _publish_result(result)

    with Session(get_engine()) as s:
        order = s.get(Order, order_id)
        if order and order.channel == "baileys":
            cust = s.get(Customer, order.customer_id)
            if cust and cust.phone_e164:
                from backend.app.channels.baileys import send_baileys
                from backend.app.channels.base import OutgoingMessage

                status_labels = {
                    "confirmed": f"Order {order_id} confirm ho gaya hai. Kuch aur chahiye to bata dein.",
                    "packed": f"Order {order_id} pack ho gaya hai aur jald nikal raha hai.",
                    "delivered": f"Order {order_id} deliver ho gaya hai. Shukriya!",
                }
                msg_text = status_labels.get(
                    body.status, f"Order {order_id} status updated: {body.status}"
                )
                await send_baileys(OutgoingMessage(to_e164=cust.phone_e164, text=msg_text))

    return {"ok": True, "order_id": order_id, "status": body.status, "flags": result.flags}


@router.get("/orders/{order_id}")
async def get_order_detail(order_id: str) -> dict[str, Any]:
    detail = queries.get_order_detail(order_id)
    if detail.get("versions") or detail.get("lines"):
        return detail
    # Fallback until U9 implements queries.get_order_detail()
    with Session(get_engine()) as s:
        order = s.get(Order, order_id)
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found")
        versions = s.exec(
            select(OrderVersion).where(OrderVersion.order_id == order_id).order_by(OrderVersion.version.asc())
        ).all()
        lines = s.exec(
            select(OrderLine)
            .where(OrderLine.order_id == order_id, OrderLine.version == order.current_version)
            .order_by(OrderLine.line_no.asc())
        ).all()
        products = {p.sku: p.name_en for p in s.exec(select(Product)).all()}
        messages = s.exec(
            select(Message).where(Message.customer_id == order.customer_id).order_by(Message.created_at.asc())
        ).all()
        moves = s.exec(select(StockMove).where(StockMove.order_id == order_id)).all()
        ledger = s.exec(select(LedgerEntry).where(LedgerEntry.order_id == order_id)).all()
        latest_ver = versions[-1] if versions else None
        return {
            "order_id": order.id,
            "status": order.status,
            "current_version": order.current_version,
            "versions": [_serialize(v) for v in versions],
            "lines": [
                {
                    **_serialize(ln),
                    "name": products.get(ln.sku, ln.sku),
                    "qty_display": f"{ln.display_qty} {ln.display_unit}",
                }
                for ln in lines
            ],
            "messages": [_serialize(m) for m in messages],
            "stock_moves": [_serialize(mv) for mv in moves],
            "ledger": [_serialize(le) for le in ledger],
            "diff": (latest_ver.diff_json or {}) if latest_ver else {},
        }


@router.get("/decisions")
async def list_decisions(status: str = Query(default="open")) -> dict[str, Any]:
    items = queries.list_decisions(status=status)
    if items:
        return {"decisions": items}
    # Fallback until U9 implements queries.list_decisions()
    with Session(get_engine()) as s:
        rows = s.exec(
            select(Decision).where(Decision.status == status).order_by(Decision.created_at.desc())
        ).all()
        return {
            "decisions": [
                {
                    "id": d.id,
                    "order_id": d.order_id,
                    "customer_id": d.customer_id,
                    "reason": d.kind,
                    "status": d.status,
                    "flags": d.flags or [],
                    "text_redacted": d.summary_redacted,
                    "created_at": d.created_at.isoformat(),
                }
                for d in rows
            ]
        }


@router.post("/decisions/{decision_id}/approve")
async def approve_decision(decision_id: int) -> dict[str, Any]:
    result = engine.owner_approve(decision_id, actor="owner")
    _publish_result(result)
    publish(DomainEvent("decision_resolved", {"decision_id": decision_id, "outcome": "approved"}))
    return {"ok": True, "decision_id": decision_id, "flags": result.flags}


@router.post("/decisions/{decision_id}/correct")
async def correct_decision(decision_id: int, body: CorrectBody) -> dict[str, Any]:
    result = engine.owner_correct(decision_id, body.correction, actor="owner")
    _publish_result(result)
    publish(DomainEvent("decision_resolved", {"decision_id": decision_id, "outcome": "corrected"}))
    return {"ok": True, "decision_id": decision_id, "flags": result.flags}


@router.post("/decisions/{decision_id}/reject")
async def reject_decision(decision_id: int, body: RejectBody) -> dict[str, Any]:
    result = engine.owner_reject(decision_id, actor="owner", reason=body.reason)
    _publish_result(result)
    publish(DomainEvent("decision_resolved", {"decision_id": decision_id, "outcome": "rejected"}))
    return {"ok": True, "decision_id": decision_id, "flags": result.flags}


@router.post("/decisions/{decision_id}/reply")
async def reply_decision(decision_id: int, body: ReplyBody) -> dict[str, Any]:
    publish(DomainEvent("owner_reply", {"decision_id": decision_id, "text": body.text}))
    return {"ok": True, "decision_id": decision_id, "sent": True}


@router.get("/stock")
async def get_stock() -> dict[str, Any]:
    items = queries.get_stock()
    if items:
        return {"items": items}
    # Fallback until U9 implements queries.get_stock()
    with Session(get_engine()) as s:
        products = s.exec(select(Product).where(Product.active.is_(True)).order_by(Product.name_en)).all()
        stock_rows = s.exec(
            select(StockMove.sku, func.coalesce(func.sum(StockMove.delta_base), 0)).group_by(StockMove.sku)
        ).all()
        avail_map = {sku: int(total) for sku, total in stock_rows}
        result: list[dict[str, Any]] = []
        for p in products:
            avail_base = avail_map.get(p.sku, 0)
            divisor = p.base_per_sale_unit or 1
            qty = round(avail_base / divisor, 2)
            if qty == int(qty):
                qty = int(qty)
            latest_price = s.exec(
                select(Price).where(Price.sku == p.sku).order_by(Price.effective_from.desc(), Price.id.desc())
            ).first()
            status = "OUT" if avail_base <= 0 else ("LOW" if avail_base <= p.reorder_level_base else "OK")
            result.append({
                "sku": p.sku,
                "name": p.name_en,
                "unit": p.sale_unit,
                "stock_qty": qty,
                "low_stock_threshold": p.reorder_level_base / divisor,
                "status": status,
                "price_paisa": latest_price.price_paisa if latest_price else None,
            })
        return {"items": result}


@router.get("/summary")
async def get_summary(day: str | None = Query(default=None)) -> dict[str, Any]:
    settings = get_settings()
    if day:
        try:
            target_day = date.fromisoformat(day)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid day format, expected YYYY-MM-DD") from exc
    else:
        target_day = datetime.now(ZoneInfo(settings.timezone)).date()
    return queries.get_daily_summary(target_day)


@router.get("/traces")
async def list_traces(limit: int = Query(default=50, ge=1, le=100)) -> dict[str, Any]:
    with Session(get_engine()) as s:
        rows = s.exec(select(Trace).order_by(Trace.started_at.desc()).limit(limit)).all()
        return {"traces": [_serialize(r) for r in rows]}


@router.get("/traces/{trace_id}")
async def get_trace(trace_id: str) -> dict[str, Any]:
    with Session(get_engine()) as s:
        trace = s.get(Trace, trace_id)
        if trace is None:
            raise HTTPException(status_code=404, detail="Trace not found")
        spans = s.exec(select(Span).where(Span.trace_id == trace_id).order_by(Span.started_at.asc())).all()
        return {"trace": _serialize(trace), "spans": [_serialize(sp) for sp in spans]}


@router.post("/import")
async def upload_import(kind: str = Form(...), file: UploadFile = File(...)) -> dict[str, Any]:
    if kind not in _ALLOWED_IMPORT_KINDS:
        raise HTTPException(status_code=400, detail=f"Unsupported kind: {kind}")
    settings = get_settings()
    settings.import_dir.mkdir(parents=True, exist_ok=True)
    suffix = Path(file.filename or "upload.csv").suffix or ".csv"
    dest = (settings.import_dir / f"{kind}_upload{suffix}").resolve()
    content = await file.read()
    dest.write_bytes(content)
    report = import_file(kind, dest)
    publish(DomainEvent("data_imported", {"kind": kind}))
    return {"ok": True, "report": _serialize(report)}


@router.post("/reset-demo")
async def reset_demo_endpoint() -> dict[str, Any]:
    reports = reset_demo()
    publish(DomainEvent("demo_reset", {}))
    return {"ok": True, "reports": [_serialize(r) for r in reports]}


@router.get("/health")
async def owner_health() -> dict[str, Any]:
    settings = get_settings()
    return {
        "status": "ok" if db_ok() else "degraded",
        "db": "ok" if db_ok() else "error",
        "git_sha": git_sha(),
        "dirty": git_dirty(),
        "channels": [c.strip() for c in settings.channels.split(",") if c.strip()],
        "keys_present": {
            "gemini": bool(settings.gemini_api_key),
            "groq": bool(settings.groq_api_key),
            "meta": bool(settings.meta_access_token),
            "twilio": bool(settings.twilio_account_sid),
        },
        "baileys_bridge_url": getattr(settings, "baileys_bridge_url", "http://127.0.0.1:3001"),
    }
