"""Human-readable ids."""
from sqlmodel import Session, select

from backend.app.models import Order


def next_order_id(session: Session) -> str:
    ids = session.exec(select(Order.id).where(Order.id.like("ORD-%"))).all()
    n = max((int(i[4:]) for i in ids if i[4:].isdigit()), default=0)
    return f"ORD-{n + 1:04d}"
