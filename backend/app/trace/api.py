"""Owner-visible tracing and newline-delimited JSON export."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterator
import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from sqlmodel import Session, select

from backend.app.db import get_engine
from backend.app.models import Customer, Span, Trace
from backend.app.owner.auth import OwnerSession, require_owner
from backend.app.safety.redact import redact

router = APIRouter(prefix="/api/traces")
Owner = Annotated[OwnerSession, Depends(require_owner)]


def _safe(value, names: tuple[str, ...] = ()):
    if isinstance(value, str):
        return redact(value, names)
    if isinstance(value, list):
        return [_safe(item, names) for item in value]
    if isinstance(value, dict):
        return {redact(str(key), names): _safe(item, names) for key, item in value.items()}
    return value


def _render(trace: Trace, spans: list[Span], customer: Customer | None) -> dict:
    names = (customer.name,) if customer and customer.name else ()
    row = _safe(trace.model_dump(mode="json"), names)
    if customer and customer.phone_masked:
        row["phone_masked"] = customer.phone_masked
    return {"trace": row, "spans": [_safe(span.model_dump(mode="json"), names) for span in spans]}


@router.get("")
def list_traces(owner: Owner, response: Response, limit: Annotated[int, Query(ge=1, le=200)] = 50) -> dict:
    response.headers["Cache-Control"] = "no-store"
    with Session(get_engine()) as session:
        traces = session.exec(select(Trace).order_by(Trace.started_at.desc(), Trace.trace_id).limit(limit)).all()
        return {"traces": [_render(row, [], session.get(Customer, row.customer_pid) if row.customer_pid else None)["trace"]
                           for row in traces]}


def _jsonl() -> Iterator[str]:
    cursor = ""
    while True:
        with Session(get_engine()) as session:
            batch = session.exec(
                select(Trace).where(Trace.trace_id > cursor).order_by(Trace.trace_id).limit(100)
            ).all()
            if not batch:
                return
            spans = session.exec(select(Span).where(Span.trace_id.in_([row.trace_id for row in batch]))
                                .order_by(Span.started_at, Span.span_id)).all()
            by_trace: dict[str, list[Span]] = defaultdict(list)
            for span in spans:
                by_trace[span.trace_id].append(span)
            people = {person.id: person for person in session.exec(select(Customer).where(
                Customer.id.in_({row.customer_pid for row in batch if row.customer_pid})
            )).all()}
            rows = [
                _render(row, by_trace[row.trace_id], people.get(row.customer_pid))
                for row in batch
            ]
            cursor = batch[-1].trace_id
        for row in rows:
            yield json.dumps(row, ensure_ascii=False) + "\n"


@router.get("/export.jsonl")
def download_traces(owner: Owner) -> StreamingResponse:
    return StreamingResponse(_jsonl(), media_type="application/x-ndjson", headers={
        "Content-Disposition": 'attachment; filename="traces.jsonl"',
        "Cache-Control": "no-store",
    })


@router.get("/{trace_id}")
def get_trace(trace_id: str, owner: Owner, response: Response) -> dict:
    response.headers["Cache-Control"] = "no-store"
    with Session(get_engine()) as session:
        trace = session.get(Trace, trace_id)
        if trace is None:
            raise HTTPException(404, "Trace not found")
        spans = session.exec(select(Span).where(Span.trace_id == trace_id).order_by(Span.started_at, Span.span_id)).all()
        customer = session.get(Customer, trace.customer_pid) if trace.customer_pid else None
        return _render(trace, spans, customer)
