"""Owner actions from the dashboard (FR-7.4-7.6, D-023): approve / correct / reject a decision, move an order.

Only the JWT-protected owner API calls these; nothing a customer sends reaches them. Each action resolves the
decision, continues the customer's order where it makes sense, and returns the replies for that customer
(every plan carries `facts["customer_id"]`; the owner API sends them to that customer).
"""
from datetime import date, datetime, timezone
from typing import Any

from sqlmodel import Session

from backend.app.domain import questions as Q
from backend.app.domain.contracts import DomainEvent, DomainResult, TurnContext
from backend.app.domain.flow import Turn
from backend.app.domain.fsm import LOCKED, PRE_CONFIRM, IllegalTransition, get_convo, transition_order
from backend.app.domain.ledger import reverse_sale
from backend.app.domain.matching import learn_alias
from backend.app.domain.stock import cancel_moves
from backend.app.domain.versions import lines_of
from backend.app.models import Correction, Customer, Decision, Order
from backend.app.models.common import utcnow

CREDIT_KINDS = {"NEW_NUMBER_CREDIT", "HIGH_VALUE_CREDIT", "CREDIT_LIMIT_EXCEEDED"}


def audit(actor: str, action: str, entity: str, entity_id: str, before: Any = None, after: Any = None,
          reason: str | None = None) -> None:
    """Hash-chained audit row via the pipeline's audit module once it lands (Adeel); never breaks an action."""
    try:
        from backend.app.safety.audit import record
    except ImportError:
        return
    try:
        record(actor=actor, action=action, entity=entity, entity_id=entity_id, before=before, after=after,
               reason=reason)
    except Exception:
        pass


class OwnerAction:
    def __init__(self, session: Session, decision_id: int, actor: str):
        self.s = session
        self.actor = actor
        self.decision = session.get(Decision, decision_id)
        self.order = session.get(Order, self.decision.order_id) if self.decision and self.decision.order_id else None
        self.turn: Turn | None = None
        if self.decision and self.decision.customer_id:
            ctx = TurnContext(self.decision.customer_id, "owner", f"owner-{decision_id}", "roman_urdu",
                              datetime.now(timezone.utc), "owner")
            self.turn = Turn(session, ctx)
            self.turn.owner_override = True

    def closed(self) -> DomainResult | None:
        if self.decision is None:
            return DomainResult([], [], ["DECISION_NOT_FOUND"])
        if self.decision.status != "open":
            return DomainResult([], [], ["DECISION_ALREADY_RESOLVED"])
        return None

    def resolve(self, status: str, resolution: dict) -> None:
        before = {"status": self.decision.status}
        self.decision.status = status
        self.decision.resolution_json = {**resolution, "actor": self.actor}
        self.decision.resolved_at = utcnow()
        self.s.add(self.decision)
        audit(self.actor, f"decision_{status}", "decision", str(self.decision.id), before,
              {"status": status, **resolution})

    def tell(self, outcome: str, text: str | None = None) -> None:
        if self.turn:
            self.turn.say("owner_result", {"outcome": outcome, "order_id": self.order.id if self.order else None,
                                           "text": text})

    def result(self) -> DomainResult:
        res = self.turn.result() if self.turn else DomainResult([], [], [])
        for plan in res.replies:
            plan.facts.setdefault("customer_id", self.decision.customer_id)
        res.events.append(DomainEvent("decision_resolved", {"decision_id": self.decision.id,
                                                             "status": self.decision.status}))
        return res

    def resume_order(self) -> None:
        """Owner cleared the hold: carry on with the customer's open order (next question or summary)."""
        if self.turn is None:
            return
        if self.order is None or self.order.status not in PRE_CONFIRM:
            if get_convo(self.s, self.decision.customer_id).state == "awaiting_owner":
                self.turn.set_convo("idle")
            return
        if self.order.status == "owner_review":
            transition_order(self.s, self.order, "needs_clarification")
        self.turn.advance(self.order)

    # ---------- actions ----------

    def approve(self) -> DomainResult:
        kind = self.decision.kind
        proposed = self.decision.proposed_action_json or {}
        if set(self.decision.flags or [kind]) & CREDIT_KINDS:
            self.tell("approved")
            if self.order is not None and self.order.status in PRE_CONFIRM:
                self.order.flags = [*(self.order.flags or []), "OWNER_APPROVED_CREDIT"]
                self.s.add(self.order)
                self.resume_order()
            elif self.order is not None and proposed.get("action") == "apply_edit" and proposed.get("lines"):
                self.turn.commit_edit(self.order, proposed["lines"], self.order.delivery_date, "owner_edit")
            else:
                self.resume_order()
        elif kind == "EDIT_AFTER_PACKED":
            self.apply_packed_edit(proposed)
        else:
            self.tell("resolved")
            self.resume_order()
        self.resolve("approved", {"kind": kind})
        return self.result()

    def apply_packed_edit(self, proposed: dict) -> None:
        """Owner accepts a change the customer asked for after packing: an owner_edit version (arch §5.2)."""
        edits = proposed.get("edits") or []
        if any(e.get("op") == "cancel" for e in edits):
            if self.order.status in LOCKED:
                lines = lines_of(self.s, self.order.id, self.order.current_version)
                total = sum(ln.line_total_paisa for ln in lines)
                cancel_moves(self.s, self.order.id, self.order.current_version, [(ln.sku, ln.qty_base) for ln in lines],
                             actor=self.actor)
                reverse_sale(self.s, self.order.customer_id, self.order.id, self.order.current_version, total,
                             self.order.payment_mode or "credit", actor=self.actor)
                transition_order(self.s, self.order, "cancelled")
                self.turn.touched.add(self.order.id)
                self.turn.say("cancelled", {"order_id": self.order.id})
            return
        self.tell("approved")
        self.turn.edit_after_confirm(self.order, edits)

    def reject(self, reason: str | None) -> DomainResult:
        if self.order is not None and self.order.status in PRE_CONFIRM:
            Q.supersede(self.s, self.decision.customer_id)
            transition_order(self.s, self.order, "rejected")
            self.turn.touched.add(self.order.id)
        if self.turn is not None and get_convo(self.s, self.decision.customer_id).state == "awaiting_owner":
            self.turn.set_convo("idle")
        self.tell("rejected", reason)
        self.resolve("rejected", {"reason": reason})
        return self.result()

    def correct(self, correction: dict) -> DomainResult:
        """Owner fixes what the bot got wrong. Supported keys (any combination):

        alias + sku (+ wrong_sku): learn "for this customer, alias means sku" and fix the open order's line.
        delivery_date (ISO): set on the open order.  reply: text for the customer.
        """
        learned: list[str] = []
        if correction.get("alias") and correction.get("sku"):
            learned = learn_alias(self.s, self.decision.customer_id, correction["alias"], correction["sku"],
                                  correction.get("wrong_sku"), self.actor)
            self.s.add(Correction(decision_id=self.decision.id, customer_id=self.decision.customer_id,
                                  original_json={"alias": correction["alias"], "sku": correction.get("wrong_sku")},
                                  corrected_json={"alias": correction["alias"], "sku": correction["sku"]}))
            if self.order is not None and self.order.status in PRE_CONFIRM and correction.get("wrong_sku"):
                for ln in lines_of(self.s, self.order.id, 0):
                    if ln.sku == correction["wrong_sku"]:
                        ln.sku, ln.match_method = correction["sku"], "owner_alias"
                        self.s.add(ln)
        if correction.get("delivery_date") and self.order is not None and self.order.status in PRE_CONFIRM:
            self.order.delivery_date = date.fromisoformat(correction["delivery_date"])
            self.s.add(self.order)
        self.tell("corrected", correction.get("reply"))
        self.resume_order()
        self.resolve("corrected", {"learned": learned, **{k: v for k, v in correction.items() if k != "reply"}})
        return self.result()


def set_status(session: Session, order_id: str, status: str, actor: str) -> DomainResult:
    """Owner moves an order along (confirmed -> packed -> out_for_delivery -> delivered). Illegal moves are
    refused without raising; the order stays as it was."""
    order = session.get(Order, order_id)
    if order is None:
        return DomainResult([], [], ["ORDER_NOT_FOUND"])
    before = order.status
    try:
        transition_order(session, order, status)
    except IllegalTransition:
        return DomainResult([], [], ["ILLEGAL_TRANSITION"])
    if status == "delivered":
        customer = session.get(Customer, order.customer_id)
        if customer is not None:  # trust for the new-number rule (D-017)
            customer.completed_orders += 1
            session.add(customer)
    audit(actor, "order_status", "order", order_id, {"status": before}, {"status": status})
    return DomainResult([], [DomainEvent("order_updated", {"order_id": order_id, "status": status})], [])
