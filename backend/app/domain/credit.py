"""Credit checks (arch §9.1, FR-4.5, D-017). Never auto-extends credit."""
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlmodel import Session

from backend.app.config import thresholds
from backend.app.domain.ledger import balance_paisa
from backend.app.models import Customer


@dataclass
class CreditCheck:
    ok: bool
    payment_mode: str
    balance_before_paisa: int
    balance_after_paisa: int
    limit_paisa: int


def check_credit(session: Session, customer: Customer, total_paisa: int, payment_mode: str,
                 old_total_paisa: int = 0) -> CreditCheck:
    """New order: balance + total <= limit. Edit: balance - old_total + new_total <= limit. Cash always passes."""
    balance = balance_paisa(session, customer.id)
    if payment_mode != "credit":
        return CreditCheck(True, payment_mode, balance, balance, customer.credit_limit_paisa)
    after = balance - old_total_paisa + total_paisa
    return CreditCheck(after <= customer.credit_limit_paisa, payment_mode, balance, after,
                       customer.credit_limit_paisa)


def is_new_number(customer: Customer | None, now: datetime | None = None) -> bool:
    """A number the shop has not vouched for (NEW_NUMBER_CREDIT).

    Unknown, or no owner-given credit limit and still under the trust thresholds (completed orders / days
    known). A customer the owner imported with a credit limit is trusted: the owner already decided.
    """
    if customer is None:
        return True
    if customer.credit_limit_paisa > 0:
        return False
    rules = thresholds().get("new_number") or {}
    now = now or datetime.now(timezone.utc)
    first = customer.first_seen_at if customer.first_seen_at.tzinfo else customer.first_seen_at.replace(tzinfo=timezone.utc)
    known_days = (now - first).total_seconds() / 86400
    return (customer.completed_orders < rules.get("min_completed_orders", 2)
            or known_days < rules.get("min_days_known", 7))
