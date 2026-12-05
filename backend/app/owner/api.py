"""Owner board reads and domain-backed status transitions."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlmodel import Session

from backend.app.db import get_engine
from backend.app.domain import engine, queries
from backend.app.events.sse import publish
from backend.app.models import Order
from backend.app.owner.auth import OwnerSession, require_owner, verify_origin

router = APIRouter(prefix="/api/owner")
Owner = Annotated[OwnerSession, Depends(require_owner)]
_NEXT_STATUS = {"confirmed": "packed", "packed": "out_for_delivery", "out_for_delivery": "delivered"}


class StatusChange(BaseModel):
    status: Literal["packed", "out_for_delivery", "delivered"]


@router.get("/board")
def board(owner: Owner, response: Response) -> dict:
    response.headers["Cache-Control"] = "no-store"
    return queries.get_board()


@router.post("/orders/{order_id}/status")
async def change_status(order_id: str, payload: StatusChange, owner: Owner, request: Request) -> dict:
    verify_origin(request)
    with Session(get_engine()) as session:
        order = session.get(Order, order_id)
        if order is None:
            raise HTTPException(404, "Order not found")
        if _NEXT_STATUS.get(order.status) != payload.status:
            raise HTTPException(409, "That status change is not available")

    result = engine.set_order_status(order_id, payload.status, owner.actor)
    with Session(get_engine()) as session:
        after = session.get(Order, order_id)
        if after is None or after.status != payload.status:
            raise HTTPException(409, "The order status did not change")
    for event in result.events:
        publish(event)
    return {"order_id": order_id, "status": payload.status}
