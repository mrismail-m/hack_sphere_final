"""Risk and anomaly rules (arch §10, FR-6.x). Pure checks; flow.py turns their results into one question or an
owner decision. Every threshold and keyword list comes from config/thresholds.yaml (D-018).
"""
import hashlib
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from statistics import median

from sqlmodel import Session, select

from backend.app.config import thresholds
from backend.app.domain.memory import PAST_STATUSES, order_lines, past_orders
from backend.app.domain.normalizer import normalize
from backend.app.models import ConversationState, Customer, Order, Product

# Owner-routed flags: no customer question, a decision row + holding reply instead.
OWNER_FLAGS = {"NEW_NUMBER_CREDIT", "HIGH_VALUE_CREDIT", "COMPLAINT", "PRICE_DISPUTE", "GENERAL_QUESTION",
               "OUT_OF_SCOPE", "HUMAN_REQUESTED", "CLARIFICATION_CAP", "NEGATIVE_SENTIMENT", "INJECTION_SUSPECT",
               "EDIT_AFTER_PACKED", "CREDIT_LIMIT_EXCEEDED"}
# These hold the open order for the owner (customer waits); the others leave the order flow running.
PAUSING_FLAGS = {"NEW_NUMBER_CREDIT", "HIGH_VALUE_CREDIT", "HUMAN_REQUESTED", "CLARIFICATION_CAP",
                 "NEGATIVE_SENTIMENT", "INJECTION_SUSPECT", "CREDIT_LIMIT_EXCEEDED"}


def cfg() -> dict:
    return thresholds()


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# ---------- keywords / text ----------

def keyword_hits(text: str | None) -> set[str]:
    """Categories whose keywords appear as whole words/phrases in the normalized text."""
    if not text:
        return set()
    norm = f" {normalize(text)} "
    return {cat for cat, words in (cfg().get("keywords") or {}).items()
            if any(f" {normalize(w)} " in norm for w in words)}


def injection_suspect(text: str | None) -> bool:
    if not text:
        return False
    return any(re.search(p, text, re.IGNORECASE) for p in cfg().get("injection_patterns") or [])


def caps_angry(text: str | None) -> bool:
    s = cfg().get("sentiment") or {}
    letters = [c for c in (text or "") if c.isascii() and c.isalpha()]
    if len(letters) < s.get("caps_min_letters", 8):
        return False
    return sum(c.isupper() for c in letters) / len(letters) >= s.get("caps_ratio", 0.7)


def record_inbound(convo: ConversationState, now: datetime) -> int:
    """Remember inbound timestamps; return how many arrived inside the burst window (this one included)."""
    s = cfg().get("sentiment") or {}
    window = timedelta(seconds=s.get("burst_window_s", 30))
    recent = [t for t in (convo.recent_inbound_ts or []) if now - datetime.fromisoformat(t) <= window]
    recent.append(now.isoformat())
    convo.recent_inbound_ts = recent[-10:]
    return len(recent)


def negative_sentiment(text: str | None, burst_count: int, question_pending: bool) -> bool:
    s = cfg().get("sentiment") or {}
    burst = question_pending and burst_count >= s.get("burst_msgs", 3)
    return caps_angry(text) or "frustration" in keyword_hits(text) or burst


def redact(text: str | None) -> str | None:
    """Text for the owner's decision card: the pipeline's redactor if present, else mask long digit runs."""
    if not text:
        return None
    try:
        from backend.app.safety.redact import redact as pipeline_redact

        return pipeline_redact(text)
    except Exception:
        return re.sub(r"\+?\d[\d\s-]{6,}\d", "[number]", text)


# ---------- quantity ----------

def max_qty(customer_type: str, sale_unit: str) -> Decimal | None:
    limits = ((cfg().get(customer_type) or {}).get("max_qty") or {})
    v = limits.get(sale_unit)
    return Decimal(str(v)) if v is not None else None


def qty_sanity(session: Session, customer: Customer, product: Product, qty_base: int) -> int | None:
    """QTY_SANITY (FR-6.1): None if fine, else a suggested qty_base.

    Suggest the largest of {q/10, q/100, q/1000, this customer's median past qty} that is within the limit.
    """
    per = product.base_per_sale_unit
    limit = max_qty(customer.customer_type, product.sale_unit)
    q = Decimal(qty_base) / per
    if qty_base > 0 and (limit is None or q <= limit):
        return None
    past = [ln.qty_base for o in past_orders(session, customer.id) for ln in order_lines(session, o)
            if ln.sku == product.sku]
    options = [q / 10, q / 100, q / 1000]
    if past:
        options.append(Decimal(int(median(past))) / per)
    ok = [o for o in options if o > 0 and (limit is None or o <= limit) and (o * per) == int(o * per)]
    if not ok:
        return int(limit * per) if limit else None
    return int(max(ok) * per)


# ---------- duplicates ----------

def content_hash(pairs: list[tuple[str, int]]) -> str:
    """sha256 of sorted sku:qty_base after matching, so "2 kg chawal" == "do kilo chawal"."""
    return hashlib.sha256("|".join(sorted(f"{s}:{q}" for s, q in pairs)).encode()).hexdigest()


def duplicate_target(session: Session, customer_id: str, now: datetime, content: str | None,
                     raw_text_hash: str | None, media_sha256: str | None) -> Order | None:
    """DUPLICATE_SUSPECT (FR-6.3, D-016): an order/draft from this customer inside the window with the same
    basket, the same raw text or the same media."""
    window = timedelta(seconds=cfg().get("duplicate_window_s", 120))
    live = ("draft", "needs_clarification", "awaiting_confirmation", "owner_review", *PAST_STATUSES)
    orders = session.exec(select(Order).where(Order.customer_id == customer_id, Order.status.in_(live),
                                              Order.channel != "import")
                          .order_by(Order.created_at.desc())).all()
    for o in orders:
        if now - _aware(o.updated_at) > window and now - _aware(o.created_at) > window:
            continue
        if ((content and o.content_hash == content) or (raw_text_hash and o.raw_text_hash == raw_text_hash)
                or (media_sha256 and o.media_sha256 == media_sha256)):
            return o
    return None


# ---------- credit / complaint ----------

def high_value_credit(customer: Customer, amount_paisa: int) -> bool:
    limit_rs = (cfg().get(customer.customer_type) or {}).get("high_value_credit_rs")
    return limit_rs is not None and amount_paisa >= int(limit_rs) * 100


def complaint_order(session: Session, customer_id: str, skus: set[str]) -> Order | None:
    """The most recent real order containing one of the items complained about, else the most recent order."""
    orders = past_orders(session, customer_id)
    for o in orders:
        if skus & {ln.sku for ln in order_lines(session, o)}:
            return o
    return orders[0] if orders else None


def clarification_cap_reached(convo: ConversationState) -> bool:
    return convo.clarification_count >= cfg().get("max_clarifications", 3)


def low_confidence(line_confidence: float | None, stt_confidence: float | None) -> bool:
    c = cfg().get("confidence") or {}
    values = [v for v in (line_confidence, stt_confidence) if v is not None]
    return bool(values) and min(values) < c.get("catalog_min", 0.7)
