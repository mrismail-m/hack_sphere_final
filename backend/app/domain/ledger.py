"""Customer ledger: append-only entries, balance derivation (arch §3, §9.1)."""
from sqlalchemy import case, func
from sqlmodel import Session, select

from backend.app.models import LedgerEntry


def balance_paisa(session: Session, customer_id: str) -> int:
    """Balance = sum(AR debits) - sum(AR credits)."""
    signed = case((LedgerEntry.direction == "debit", LedgerEntry.amount_paisa), else_=-LedgerEntry.amount_paisa)
    total = session.exec(
        select(func.coalesce(func.sum(signed), 0)).where(
            LedgerEntry.customer_id == customer_id, LedgerEntry.account == "AR"
        )
    ).one()
    return int(total)
