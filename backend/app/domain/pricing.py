"""Prices: effective price lookup. Full pricing rules (bulk, piece, rounding, substitute diff) land in U5."""
from sqlmodel import Session, select

from backend.app.models import Price
from backend.app.models.common import utcnow


def current_price_paisa(session: Session, sku: str) -> int | None:
    """Latest price with effective_from <= now, per sale unit."""
    row = session.exec(
        select(Price).where(Price.sku == sku, Price.effective_from <= utcnow())
        .order_by(Price.effective_from.desc(), Price.id.desc())
    ).first()
    return row.price_paisa if row else None
