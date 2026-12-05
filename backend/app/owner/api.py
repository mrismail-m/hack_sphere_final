"""Owner dashboard REST API (no auth gating per user request)."""
from __future__ import annotations

from dataclasses import asdict, is_dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from backend.app.config import get_settings
from backend.app.db import db_ok, get_engine
from backend.app.domain import engine, queries
from backend.app.domain.contracts import DomainEvent
from backend.app.events.sse import publish
from backend.app.importer.loader import import_file, reset_demo
from backend.app.main import git_dirty, git_sha
from backend.app.models import Span, Trace

router = APIRouter(prefix="/api/owner", tags=["owner"])

_ALLOWED_IMPORT_KINDS = {"products", "stock", "prices", "customers", "order_history"}


class StatusUpdateBody(BaseModel):
    status: str = Field(min_length=1, max_length=64)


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
    return {"columns": queries.get_board()}


@router.post("/orders/{order_id}/status")
async def update_order_status(order_id: str, body: StatusUpdateBody) -> dict[str, Any]:
    result = engine.set_order_status(order_id, body.status, actor="owner")
    if result.events:
        _publish_result(result)
    else:
        publish(DomainEvent("order_updated", {"order_id": order_id, "status": body.status}))
    return {"ok": True, "order_id": order_id, "status": body.status, "flags": result.flags}


@router.get("/orders/{order_id}")
async def get_order_detail(order_id: str) -> dict[str, Any]:
    return queries.get_order_detail(order_id)


@router.get("/decisions")
async def list_decisions(status: str = Query(default="open")) -> dict[str, Any]:
    return {"decisions": queries.list_decisions(status=status)}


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
    return {"items": queries.get_stock()}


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
