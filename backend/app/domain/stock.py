"""Stock: availability is the sum of append-only stock moves (D-011)."""
from sqlalchemy import func
from sqlmodel import Session, select

from backend.app.models import StockMove


def available_base(session: Session, sku: str) -> int:
    total = session.exec(select(func.coalesce(func.sum(StockMove.delta_base), 0)).where(StockMove.sku == sku)).one()
    return int(total)
