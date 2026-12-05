"""Order and conversation state machines (arch §5). Illegal moves raise; callers never set status directly."""
from sqlmodel import Session

from backend.app.models import ConversationState, Order
from backend.app.models.common import utcnow

PRE_CONFIRM = ("draft", "needs_clarification", "awaiting_confirmation", "owner_review")
EDITABLE_AFTER_CONFIRM = ("confirmed",)
LOCKED = ("packed", "out_for_delivery", "delivered")  # D-014: customer edits blocked

ORDER_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"needs_clarification", "awaiting_confirmation", "owner_review", "cancelled"},
    "needs_clarification": {"needs_clarification", "awaiting_confirmation", "owner_review", "cancelled"},
    "awaiting_confirmation": {"confirmed", "needs_clarification", "owner_review", "cancelled",
                              "awaiting_confirmation"},
    "owner_review": {"awaiting_confirmation", "needs_clarification", "rejected", "confirmed", "cancelled"},
    "confirmed": {"confirmed", "packed", "cancelled"},
    "packed": {"packed", "out_for_delivery", "delivered"},
    "out_for_delivery": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
    "rejected": set(),
}

CONVO_TRANSITIONS: dict[str, set[str]] = {
    "idle": {"idle", "asking", "awaiting_confirmation", "awaiting_owner"},
    "asking": {"asking", "awaiting_confirmation", "awaiting_owner", "idle"},
    "awaiting_confirmation": {"idle", "asking", "awaiting_owner", "awaiting_confirmation"},
    "awaiting_owner": {"asking", "awaiting_confirmation", "idle", "awaiting_owner"},
}


class IllegalTransition(ValueError):
    pass


def transition_order(session: Session, order: Order, to: str) -> None:
    if to not in ORDER_TRANSITIONS.get(order.status, set()):
        raise IllegalTransition(f"order {order.id}: {order.status} -> {to}")
    order.status = to
    order.updated_at = utcnow()
    session.add(order)


def get_convo(session: Session, customer_id: str) -> ConversationState:
    convo = session.get(ConversationState, customer_id)
    if convo is None:
        convo = ConversationState(customer_id=customer_id)
        session.add(convo)
    return convo


def transition_convo(session: Session, convo: ConversationState, to: str) -> None:
    if to not in CONVO_TRANSITIONS.get(convo.state, set()):
        raise IllegalTransition(f"conversation {convo.customer_id}: {convo.state} -> {to}")
    convo.state = to
    convo.updated_at = utcnow()
    session.add(convo)
