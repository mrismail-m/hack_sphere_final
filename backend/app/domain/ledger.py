"""Customer ledger: append-only double entries, balance derivation (arch §3, §9.1).

Credit sale: debit AR, credit SALES. Cash sale: debit CASH, credit SALES. Edit: reverse the old version and
repost the new one under one txn_id. Payment: debit CASH, credit AR. Balance = sum(AR debits) - sum(AR credits).
"""
import uuid

from sqlalchemy import case, func
from sqlmodel import Session, select

from backend.app.models import LedgerEntry


def balance_paisa(session: Session, customer_id: str) -> int:
    signed = case((LedgerEntry.direction == "debit", LedgerEntry.amount_paisa), else_=-LedgerEntry.amount_paisa)
    total = session.exec(
        select(func.coalesce(func.sum(signed), 0)).where(
            LedgerEntry.customer_id == customer_id, LedgerEntry.account == "AR"
        )
    ).one()
    return int(total)


def new_txn_id() -> str:
    return "TXN-" + uuid.uuid4().hex[:12]


def _pair(session: Session, txn_id: str, customer_id: str, debit: str, credit: str, amount: int, kind: str,
          order_id: str | None, version: int | None, actor: str) -> None:
    if amount <= 0:
        return
    for account, direction in ((debit, "debit"), (credit, "credit")):
        session.add(LedgerEntry(txn_id=txn_id, customer_id=customer_id, account=account, direction=direction,
                                amount_paisa=amount, kind=kind, order_id=order_id, version=version, actor=actor))


def _sale_account(payment_mode: str) -> str:
    return "AR" if payment_mode == "credit" else "CASH"


def post_sale(session: Session, customer_id: str, order_id: str, version: int, total_paisa: int,
              payment_mode: str, actor: str = "system") -> str:
    txn = new_txn_id()
    _pair(session, txn, customer_id, _sale_account(payment_mode), "SALES", total_paisa,
          "credit_sale" if payment_mode == "credit" else "cash_sale", order_id, version, actor)
    return txn


def repost_edit(session: Session, customer_id: str, order_id: str, old_version: int, old_total_paisa: int,
                new_version: int, new_total_paisa: int, payment_mode: str, actor: str = "system") -> str:
    """Reverse the previous version and post the new one, same txn_id (arch §9.1)."""
    txn = new_txn_id()
    acct = _sale_account(payment_mode)
    _pair(session, txn, customer_id, "SALES", acct, old_total_paisa, "reversal", order_id, old_version, actor)
    _pair(session, txn, customer_id, acct, "SALES", new_total_paisa,
          "credit_sale" if payment_mode == "credit" else "cash_sale", order_id, new_version, actor)
    return txn


def reverse_sale(session: Session, customer_id: str, order_id: str, version: int, total_paisa: int,
                 payment_mode: str, actor: str = "system") -> str:
    txn = new_txn_id()
    _pair(session, txn, customer_id, "SALES", _sale_account(payment_mode), total_paisa, "reversal",
          order_id, version, actor)
    return txn


def record_payment(session: Session, customer_id: str, amount_paisa: int, actor: str) -> str:
    txn = new_txn_id()
    _pair(session, txn, customer_id, "CASH", "AR", amount_paisa, "payment", None, None, actor)
    return txn
