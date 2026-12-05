"""One customer turn: extraction or button tap -> draft order, questions, confirmation (arch §5, §10).

Everything money-related is decided here in code; the extraction only says what the customer seems to want.
Only one question is ever sent per reply (FR-0.1). Entry points live in engine.py.
"""
from __future__ import annotations

from typing import Any

from sqlmodel import Session, select

from backend.app.config import get_settings
from backend.app.domain import questions as Q
from backend.app.domain import risk
from backend.app.domain.confirm import is_pure_confirmation, is_pure_no
from backend.app.domain.contracts import DomainEvent, DomainResult, Option, ReplyPlan, TurnContext
from backend.app.domain.credit import check_credit, is_new_number
from backend.app.domain.fsm import PRE_CONFIRM, get_convo, transition_convo, transition_order
from backend.app.domain.ids import next_order_id
from backend.app.domain.ledger import balance_paisa, post_sale
from backend.app.domain.matching import AUTO, DID_YOU_MEAN, SILENT, UNKNOWN, Candidate, match_item
from backend.app.domain.memory import HistoryLine, past_orders, repeat_last, repeat_usual
from backend.app.domain.pricing import current_price_paisa, find_substitutes, price_line, substitute_diff
from backend.app.domain.stock import available_base, confirm_moves, missing_for, stock_status
from backend.app.domain.units import (
    QTY_MISSING, QTY_NOT_WHOLE, UNIT_AMBIGUOUS, UNIT_CONFLICT, UNIT_MISSING, convert, line_quantity,
)
from backend.app.domain.versions import clear_draft, lines_of, next_line_no, reprice_draft, snapshot
from backend.app.models import Customer, Decision, Order, OrderLine, PendingQuestion, Product
from backend.app.models.common import utcnow

OWNER_INTENTS = {"complaint": "COMPLAINT", "price_dispute": "PRICE_DISPUTE", "general_question": "GENERAL_QUESTION",
                 "out_of_scope": "OUT_OF_SCOPE", "request_human": "HUMAN_REQUESTED"}
ORDER_INTENTS = {"new_order", "add_items", "edit_order", "answer", "unclear"}
LIST_TITLE, BUTTON_TITLE = 24, 20


def rs(paisa: int) -> str:
    """Rs 1,450 style label for button titles (templates format money themselves)."""
    rupees = paisa / 100
    return f"Rs {rupees:,.0f}" if rupees == int(rupees) else f"Rs {rupees:,.2f}"


def _short(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"


def _line_dict(line: Any) -> dict:
    """An extracted Line as plain data (pipeline schema read by attribute, so domain needs no LLM import)."""
    return {k: getattr(line, k, None) for k in
            ("raw_span", "item", "quantity", "quantity_text", "unit", "unit_text", "brand", "is_history_ref",
             "confidence")}


class Turn:
    def __init__(self, session: Session, ctx: TurnContext):
        self.s = session
        self.ctx = ctx
        self.customer: Customer | None = session.get(Customer, ctx.customer_id)
        self.replies: list[ReplyPlan] = []
        self.events: list[DomainEvent] = []
        self.flags: list[str] = []
        self.touched: set[str] = set()
        self.text: str | None = ctx.raw_text
        self.replace_existing = False

    # ---------- helpers ----------

    def result(self) -> DomainResult:
        for order_id in sorted(self.touched):
            order = self.s.get(Order, order_id)
            if order:
                self.events.append(DomainEvent("order_updated", {"order_id": order.id, "status": order.status}))
        return DomainResult(self.replies, self.events, list(dict.fromkeys(self.flags)))

    def span(self, step: str, inp: Any, out: Any, flags: list[str] | None = None) -> None:
        """Deterministic step for the trace (0 tokens). The tracer is Adeel's; skip quietly until it lands."""
        try:
            from backend.app.trace.tracer import code_span
        except ImportError:
            return
        try:
            code_span(self.ctx.trace_id, step, inp, out, flags)
        except Exception:  # tracing must never break an order
            pass

    def say(self, key: str, facts: dict | None = None, options: list[Option] | None = None,
            attach: tuple[str, int] | None = None) -> None:
        self.replies.append(ReplyPlan(key, facts or {}, options or [], attach))

    def open_order(self) -> Order | None:
        return self.s.exec(select(Order).where(Order.customer_id == self.ctx.customer_id,
                                               Order.status.in_(PRE_CONFIRM))
                           .order_by(Order.created_at.desc())).first()

    def draft(self, payment_hint: str | None = None) -> Order:
        order = self.open_order()
        if order is None:
            order = Order(id=next_order_id(self.s), customer_id=self.ctx.customer_id, status="draft",
                          channel=self.ctx.channel, raw_text_hash=self.ctx.raw_text_hash,
                          media_sha256=self.ctx.media_sha256,
                          payment_mode=self.customer.default_payment if self.customer else "credit")
            self.s.add(order)
            self.s.flush()
            convo = get_convo(self.s, self.ctx.customer_id)
            convo.active_order_id = order.id
            self.s.add(convo)
        if payment_hint in ("cash", "credit"):
            order.payment_mode = payment_hint
        self.touched.add(order.id)
        return order

    def product(self, sku: str) -> Product:
        return self.s.get(Product, sku)

    def qty_display(self, qty_base: int, product: Product, number: str | None = None, unit: str | None = None) -> str:
        if number and unit:
            return f"{number} {unit}"
        per = product.base_per_sale_unit
        if qty_base % per == 0:
            return f"{qty_base // per} {product.sale_unit}"
        return f"{qty_base} {product.base_unit}"

    def set_status(self, order: Order, to: str) -> None:
        if order.status != to:
            transition_order(self.s, order, to)
        self.touched.add(order.id)

    def set_convo(self, to: str) -> None:
        transition_convo(self.s, get_convo(self.s, self.ctx.customer_id), to)

    # ---------- extraction ----------

    def run_extraction(self, ex: Any) -> None:
        intent = getattr(ex, "intent", "unclear")
        lines = list(getattr(ex, "lines", None) or [])
        edits = list(getattr(ex, "edits", None) or [])
        answer = getattr(ex, "answer_to_pending", None)
        text = self.ctx.raw_text or getattr(ex, "transcript", None)
        hint = getattr(ex, "payment_hint", None)
        stated = getattr(ex, "stated_amount_rs", None)
        self.text = text
        self.maybe_greet(intent)

        # Keyword backstops (arch §4) run whatever the LLM said.
        hits = risk.keyword_hits(text)
        if "human" in hits:
            intent = "request_human"
        elif "complaint" in hits and intent not in OWNER_INTENTS:
            intent = "complaint"
        elif "price_dispute" in hits and intent not in OWNER_INTENTS:
            intent = "price_dispute"
        if "credit" in hits:
            hint = "credit"
        if "history" in hits and not lines and intent in ORDER_INTENTS:
            intent = "repeat_last"

        q = Q.asked(self.s, self.ctx.customer_id)
        burst = risk.record_inbound(get_convo(self.s, self.ctx.customer_id), self.ctx.now)

        if risk.injection_suspect(text):
            # Items are still captured for the owner; nothing in the text can act on prices or approvals.
            order = self.draft(hint) if lines else self.open_order()
            if order is not None:
                Q.supersede(self.s, self.ctx.customer_id)
                for line in lines:
                    self.add_line(order, _line_dict(line))
            self.route_owner(["INJECTION_SUSPECT"], "injection", order)
            return
        # A clean answer to the question on screen is never "frustration", however fast it came.
        if q and not lines and not edits and not risk.caps_angry(text) and self.answer_text(q, answer, text):
            return
        if risk.negative_sentiment(text, burst, q is not None):
            self.route_owner(["NEGATIVE_SENTIMENT"], "sentiment", self.open_order())
            return
        if q and not lines and not edits and self.answer_text(q, answer, text):
            return

        if intent in OWNER_INTENTS:
            self.owner_intent(intent, lines)
            return
        if hint == "credit" and (lines or stated) and is_new_number(self.customer, self.ctx.now):
            self.new_number_credit(lines, hint, stated)
            return
        if intent in ("repeat_last", "repeat_usual"):
            self.propose_history(intent, hint)
            return
        if intent == "greeting" and not lines:
            if not self.replies:
                self.say("greeting_consent", {"shop_name": get_settings().shop_name})
            self.resend_pending()
            return
        if intent == "balance_query" and self.customer:
            self.say("balance_info", {"balance": balance_paisa(self.s, self.customer.id),
                                      "limit": self.customer.credit_limit_paisa})
            return
        if intent == "price_or_stock_query" and lines:
            self.price_info(lines[0])
            return
        if intent == "cancel_order":
            self.cancel_open()
            return
        if lines and (intent in ORDER_INTENTS or q is not None):
            line_dicts = [_line_dict(line) for line in lines]
            if self.duplicate(line_dicts):
                return
            order = self.draft(hint)
            # "haan lekin rice 5 kg" / an edit: a line for an item already in the draft sets its quantity.
            self.replace_existing = intent in ("answer", "edit_order") or (q is not None and q.kind == "confirm")
            # New lines replace open free-text questions; a pending confirm is now stale.
            Q.supersede(self.s, self.ctx.customer_id, ("what_change", "confirm", "low_confidence"))
            for line in line_dicts:
                self.add_line(order, line)
            self.advance(order)
            return
        if q:
            self.resend_pending()
            return
        self.say("sorry_retry")

    def maybe_greet(self, intent: str) -> None:
        c = self.customer
        if c is None or c.consent_shown_at is not None:
            return
        first_contact = c.credit_limit_paisa == 0 and not past_orders(self.s, c.id)
        if first_contact or intent == "greeting":
            self.say("greeting_consent", {"shop_name": get_settings().shop_name})
            c.consent_shown_at = utcnow()
            self.s.add(c)

    # ---------- lines ----------

    def add_line(self, order: Order, line: dict) -> None:
        item = (line.get("item") or line.get("raw_span") or "").strip()
        if risk.low_confidence(line.get("confidence"), self.ctx.stt_confidence):
            # Never guess a line we could not read or hear clearly: ask about this line only.
            self.flags.append("LOW_CONFIDENCE")
            self.ask(order, Q.Issue("low_confidence", "ask_low_confidence_line",
                                    {"raw_span": line.get("raw_span") or item}, [], {"line": line}))
            return
        m = match_item(self.s, item, self.ctx.customer_id, line.get("brand"), bool(line.get("is_history_ref")))
        self.flags += m.flags
        self.span("catalog_match", {"item": item}, {"decision": m.decision, "sku": m.sku, "method": m.method,
                                                    "score": m.score}, m.flags)
        if m.decision in (AUTO, SILENT):
            self.resolve(order, line, m.sku, m.method or "alias", m.score, m.history_line)
        elif m.decision == DID_YOU_MEAN:
            sug = m.candidates[0]
            self.ask(order, Q.Issue("did_you_mean", "ask_did_you_mean",
                                    {"item_text": item, "suggestion": {"name": sug.name, "price": sug.price_paisa}},
                                    [Q.Opt("yes", "Haan"), Q.Opt("no", "Nahi")],
                                    {"line": line, "sku": sug.sku}))
        else:
            self.ask_item_choice(order, line, item, m.candidates, unknown=m.decision == UNKNOWN)

    def ask_item_choice(self, order: Order, line: dict, item: str, cands: list[Candidate], unknown: bool) -> None:
        opts = [Q.Opt(c.sku, _short(c.name, LIST_TITLE), f"{rs(c.price_paisa or 0)}/{c.sale_unit}") for c in cands]
        if unknown:
            opts = opts[:9] + [Q.Opt("skip", "Nahi chahiye")]
        self.ask(order, Q.Issue("item_choice", "ask_item_choice",
                                {"item_text": item, "unknown": unknown,
                                 "candidates": [{"name": c.name, "unit": c.sale_unit, "price": c.price_paisa}
                                                for c in cands]},
                                opts, {"line": line}))

    def resolve(self, order: Order, line: dict, sku: str, method: str, score: float | None,
                history: HistoryLine | None = None, qty_base: int | None = None,
                display: tuple[str, str] | None = None, substituted_from: str | None = None) -> None:
        """Item is known: settle the quantity, then stock, then add the draft line (or ask one question)."""
        product = self.product(sku)
        ctx = {"line": line, "sku": sku, "method": method, "score": score}
        name = product.name_en
        if qty_base is None:
            stated = line.get("quantity_text") or line.get("quantity") is not None
            if history and not stated:
                qty_base, display = history.qty_base, (history.display_qty, history.display_unit)
            else:
                qr = line_quantity(line.get("quantity_text"), line.get("unit_text"), line.get("unit"),
                                   line.get("quantity"), product)
                self.span("normalize_units", {"quantity_text": line.get("quantity_text"),
                                              "unit_text": line.get("unit_text")},
                          {"qty_base": qr.qty_base, "unit": qr.unit_label}, qr.flags)
                self.flags += [f for f in qr.flags if f in (UNIT_CONFLICT, UNIT_AMBIGUOUS)]
                if UNIT_CONFLICT in qr.flags and len(qr.alternatives) == 2:
                    self.ask_unit_conflict(order, product, qr, ctx)
                    return
                if UNIT_CONFLICT in qr.flags or UNIT_AMBIGUOUS in qr.flags or (
                        UNIT_MISSING in qr.flags and not self.bought_before(sku)):
                    self.ask(order, Q.Issue("unit_ambiguous", "ask_unit_ambiguous",
                                            {"item_name": name, "unit_text": line.get("unit_text") or ""},
                                            [], ctx))
                    return
                if QTY_MISSING in qr.flags or QTY_NOT_WHOLE in qr.flags or qr.qty_base is None:
                    self.ask(order, Q.Issue("quantity", "ask_quantity", {"item_name": name}, [], ctx))
                    return
                qty_base, display = qr.qty_base, (qr.display_qty, qr.unit_label or product.sale_unit)
        self.place(order, product, qty_base, display, method, score, line, history, substituted_from)

    def bought_before(self, sku: str) -> bool:
        from backend.app.domain.memory import recent_skus

        return sku in recent_skus(self.s, self.ctx.customer_id, limit=50)

    def ask_unit_conflict(self, order: Order, product: Product, qr: Any, ctx: dict) -> None:
        (ka, qa), (kb, qb) = list(qr.alternatives.items())
        pa, pb = price_line(self.s, product.sku, qa), price_line(self.s, product.sku, qb)
        a_disp = f"{qr.display_qty} {ka}"
        b_disp = f"{qr.display_qty} {kb}"
        self.ask(order, Q.Issue("unit_conflict", "ask_unit_conflict",
                                {"item_name": product.name_en,
                                 "a": {"qty_display": a_disp, "price": pa.line_total_paisa},
                                 "b": {"qty_display": b_disp, "price": pb.line_total_paisa}},
                                [Q.Opt("a", _short(f"{a_disp} {rs(pa.line_total_paisa)}", BUTTON_TITLE)),
                                 Q.Opt("b", _short(f"{b_disp} {rs(pb.line_total_paisa)}", BUTTON_TITLE))],
                                {**ctx, "a": [qa, qr.display_qty, ka], "b": [qb, qr.display_qty, kb]}))

    def place(self, order: Order, product: Product, qty_base: int, display: tuple[str, str] | None, method: str,
              score: float | None, line: dict, history: HistoryLine | None = None,
              substituted_from: str | None = None, sanity_ok: bool = False) -> None:
        """Quantity sanity, stock check, then add to the draft. Out of stock -> substitute question; short -> offer what's left."""
        sku = product.sku
        if self.replace_existing:
            for ln in lines_of(self.s, order.id, 0):
                if ln.sku == sku:
                    self.s.delete(ln)
            self.s.flush()
        already = sum(ln.qty_base for ln in lines_of(self.s, order.id, 0) if ln.sku == sku)
        available = available_base(self.s, sku)
        disp = display or (None, None)
        ctx = {"line": line, "sku": sku, "method": method, "score": score, "qty_base": qty_base,
               "display": list(disp), "substituted_from": substituted_from}
        if not sanity_ok:
            suggested = risk.qty_sanity(self.s, self.customer, product, qty_base)
            if suggested is not None:  # FR-6.1: checked before stock, per customer type
                self.flags.append("QTY_SANITY")
                asked_disp = self.qty_display(qty_base, product, *disp)
                sugg_disp = self.qty_display(suggested, product)
                self.ask(order, Q.Issue("qty_sanity", "ask_qty_sanity",
                                        {"item_name": product.name_en, "asked": {"qty_display": asked_disp},
                                         "suggested": {"qty_display": sugg_disp}},
                                        [Q.Opt("suggested", _short(sugg_disp, BUTTON_TITLE)),
                                         Q.Opt("asked", _short(asked_disp, BUTTON_TITLE))],
                                        {**ctx, "suggested": suggested}))
                return
        self.span("stock_check", {"sku": sku, "qty_base": qty_base + already}, {"available": available})
        if available - already <= 0:
            self.flags.append("OUT_OF_STOCK")
            subs = find_substitutes(self.s, sku, qty_base, self.ctx.customer_id)
            if subs:
                sub = self.product(subs[0])
                diff = substitute_diff(self.s, sku, sub.sku, qty_base)
                self.ask(order, Q.Issue(
                    "substitute", "ask_substitute",
                    {"original": {"name": product.name_en}, "from_history": history is not None,
                     "substitute": {"name": sub.name_en, "type_note": sub.name_en,
                                    "price": current_price_paisa(self.s, sub.sku)},
                     "diff": diff.unit_diff_paisa, "line_diff": diff.line_diff_paisa,
                     "qty_display": self.qty_display(qty_base, product, *disp)},
                    [Q.Opt("yes", "Haan"), Q.Opt("no", "Nahi")], {**ctx, "sub_sku": sub.sku}))
            else:
                self.ask(order, Q.Issue("exceeds_stock", "ask_exceeds_stock",
                                        {"item_name": product.name_en, "available": {"qty_display": "0"}},
                                        [Q.Opt("cancel", "Line hata dein")], {**ctx, "available": 0}))
            return
        if available - already < qty_base:
            self.flags.append("EXCEEDS_STOCK")
            left = available - already
            self.ask(order, Q.Issue("exceeds_stock", "ask_exceeds_stock",
                                    {"item_name": product.name_en,
                                     "available": {"qty_display": self.qty_display(left, product)}},
                                    [Q.Opt("take", _short(f"{self.qty_display(left, product)} le lein",
                                                          BUTTON_TITLE)),
                                     Q.Opt("cancel", "Line hata dein")], {**ctx, "available": left}))
            return
        pl = price_line(self.s, sku, qty_base)
        number, unit = disp
        if not number:
            number, unit = self.qty_display(qty_base, product).split(" ", 1)
        self.s.add(OrderLine(order_id=order.id, version=0, line_no=next_line_no(self.s, order.id), sku=sku,
                             qty_base=qty_base, display_qty=number, display_unit=unit,
                             unit_price_paisa=pl.unit_price_paisa, pricing_rule=pl.pricing_rule,
                             line_total_paisa=pl.line_total_paisa, source_text=line.get("raw_span"),
                             match_method=method, match_score=score, substituted_from_sku=substituted_from))
        self.s.flush()

    # ---------- questions ----------

    def ask(self, order: Order, issue: Q.Issue) -> None:
        Q.enqueue(self.s, self.ctx.customer_id, order.id, issue)
        self.span("question_select", {"kind": issue.kind}, {"template": issue.template_key})

    def plan_for(self, q: PendingQuestion) -> ReplyPlan:
        data = q.options_json or {}
        opts = [Option(Q.option_id(q, o["key"]), o["label"], o.get("description")) for o in data.get("options", [])]
        return ReplyPlan(q.question_key, data.get("facts", {}), opts)

    def advance(self, order: Order | None) -> None:
        """Send the head question, or the confirmation summary when nothing is left to ask."""
        if order is None:
            return
        self.s.flush()
        h = Q.head(self.s, self.ctx.customer_id)
        convo = get_convo(self.s, self.ctx.customer_id)
        if h is not None:
            if h.status == "open":
                if h.kind != "confirm":
                    if risk.clarification_cap_reached(convo):
                        # The bot keeps failing on this order: hand over instead of asking again.
                        self.route_owner(["CLARIFICATION_CAP"], "cap", order)
                        return
                    convo.clarification_count += 1
                Q.mark_asked(self.s, h)
            if h.kind == "confirm":
                self.set_status(order, "awaiting_confirmation")
                self.set_convo("awaiting_confirmation")
            else:
                self.set_status(order, "needs_clarification")
                self.set_convo("asking")
            self.replies.append(self.plan_for(h))
            return
        if not lines_of(self.s, order.id, 0):
            self.set_status(order, "cancelled")
            self.set_convo("idle")
            self.say("cancelled", {"order_id": order.id})
            return
        self.summarize(order)

    def summarize(self, order: Order) -> None:
        total = reprice_draft(self.s, order.id)
        lines_now = lines_of(self.s, order.id, 0)
        order.content_hash = risk.content_hash([(ln.sku, ln.qty_base) for ln in lines_now])
        self.s.add(order)
        mode = order.payment_mode or "credit"
        if mode == "credit" and "OWNER_APPROVED_CREDIT" not in (order.flags or []):
            flags = []
            if is_new_number(self.customer, self.ctx.now):
                flags.append("NEW_NUMBER_CREDIT")  # D-017: never extend credit to an unknown number
            if risk.high_value_credit(self.customer, total):
                flags.append("HIGH_VALUE_CREDIT")
            if flags:
                self.route_owner(flags, "credit", order, proposed={"action": "approve_credit", "total": total})
                return
        credit = check_credit(self.s, self.customer, total, mode)
        self.span("credit_check", {"total": total, "payment_mode": order.payment_mode},
                  {"ok": credit.ok, "balance_after": credit.balance_after_paisa})
        if not credit.ok:
            self.flags.append("CREDIT_LIMIT_EXCEEDED")
            self.ask(order, Q.Issue("credit_limit", "ask_credit_limit",
                                    {"total": total, "balance": credit.balance_before_paisa,
                                     "limit": credit.limit_paisa},
                                    [Q.Opt("cash", "Cash"), Q.Opt("reduce", "Kam karein"),
                                     Q.Opt("owner", "Owner se poochein")]))
            self.advance(order)
            return
        lines = []
        for ln in lines_of(self.s, order.id, 0):
            p = self.product(ln.sku)
            note = None
            if ln.substituted_from_sku:
                note = f"instead of {self.product(ln.substituted_from_sku).name_en}"
            elif ln.pricing_rule.startswith("bulk"):
                note = ln.pricing_rule
            lines.append({"name": p.name_en, "name_ur": p.name_ur, "qty_display": f"{ln.display_qty} {ln.display_unit}",
                          "unit_price": ln.unit_price_paisa, "line_total": ln.line_total_paisa, "note": note,
                          "match_method": ln.match_method})
        facts = {"order_id": order.id, "version": order.current_version + 1, "lines": lines, "total": total,
                 "balance_before": credit.balance_before_paisa, "balance_after": credit.balance_after_paisa,
                 "limit": credit.limit_paisa, "delivery": order.delivery_date.isoformat() if order.delivery_date
                 else None, "payment_mode": order.payment_mode}
        Q.supersede(self.s, self.ctx.customer_id, ("confirm",))
        self.ask(order, Q.Issue("confirm", "confirm_summary", facts,
                                [Q.Opt("confirm", _short(f"Confirm {rs(total)}", BUTTON_TITLE)),
                                 Q.Opt("edit", "Edit"), Q.Opt("cancel", "Cancel")],
                                {"total": total}, affects_price=True))
        self.advance(order)

    def resend_pending(self) -> None:
        q = Q.asked(self.s, self.ctx.customer_id) or Q.head(self.s, self.ctx.customer_id)
        if q is not None:
            if q.status == "open":
                Q.mark_asked(self.s, q)
            self.replies.append(self.plan_for(q))

    # ---------- answers ----------

    def answer_text(self, q: PendingQuestion, answer: Any, text: str | None) -> bool:
        """Bind a free-text reply to the question on screen. True if it answered it."""
        keys = Q.option_keys(q)
        kind = getattr(answer, "kind", None) if answer is not None else None
        key: str | None = None
        if q.kind == "confirm":
            # D-019: only a pure confirmation confirms; the LLM's "yes" alone is not enough when text exists.
            if is_pure_confirmation(text) or (text is None and kind == "yes"):
                key = "confirm"
            elif is_pure_no(text) or (text is None and kind == "no"):
                key = "edit"
        elif kind == "option" and getattr(answer, "option_index", None):
            key = Q.option_by_index(q, answer.option_index)
        elif (kind == "yes" or is_pure_confirmation(text)) and keys:
            key = "yes" if "yes" in keys else keys[0]
        elif (kind == "no" or is_pure_no(text)) and keys:
            key = "no" if "no" in keys else ("cancel" if "cancel" in keys else None)
        if key is not None and key in keys:
            self.apply(q, key)
            return True
        if q.kind == "low_confidence" and (kind == "yes" or is_pure_confirmation(text)):
            self.apply(q, "yes")
            return True
        if not keys and q.kind in ("quantity", "unit_ambiguous"):
            phrase = text or " ".join(str(x) for x in (getattr(answer, "quantity", None),
                                                       getattr(answer, "unit", None)) if x is not None)
            if phrase:
                self.apply(q, "text", phrase)
                return True
        return False

    def apply(self, q: PendingQuestion, key: str, phrase: str | None = None) -> None:
        data = q.options_json or {}
        ctx = data.get("context") or {}
        order = self.s.get(Order, q.order_id) if q.order_id else self.draft()
        Q.close(self.s, q)
        self.touched.add(order.id)
        line = ctx.get("line") or {}
        k = q.kind

        if k == "confirm":
            {"confirm": self.confirm, "edit": self.ask_what_change, "cancel": self.cancel_order}[key](order)
            return
        if k == "duplicate":
            if ctx.get("target_open"):
                self.advance(order)  # never double a draft's lines: carry on with the one order
            elif key == "yes":
                new_order = self.draft()
                for ln in ctx.get("lines", []):
                    self.add_line(new_order, ln)
                self.advance(new_order)
            else:
                self.set_convo("idle")
                self.say("cancelled", {"order_id": None, "duplicate_of": order.id})
            return
        if k == "qty_sanity":
            qty = ctx["suggested"] if key == "suggested" else ctx["qty_base"]
            display = None if key == "suggested" else (tuple(ctx["display"]) if ctx["display"][0] else None)
            self.place(order, self.product(ctx["sku"]), qty, display, ctx["method"], ctx.get("score"), line,
                       substituted_from=ctx.get("substituted_from"), sanity_ok=True)
            self.advance(order)
            return
        if k == "low_confidence":
            self.add_line(order, {**line, "confidence": 1.0})  # customer confirmed what we read
            self.advance(order)
            return
        if k == "item_choice":
            if key != "skip":
                self.resolve(order, line, key, "customer_pick", None)
        elif k == "did_you_mean":
            if key == "yes":
                self.resolve(order, line, ctx["sku"], "fuzzy", None)
            else:
                m = match_item(self.s, line.get("item") or "", self.ctx.customer_id)
                cands = [c for c in m.candidates if c.sku != ctx["sku"]] or m.candidates
                self.ask_item_choice(order, line, line.get("item") or "", cands, unknown=True)
        elif k == "unit_conflict":
            qty, number, unit = ctx[key]
            self.place(order, self.product(ctx["sku"]), qty, (number, unit), ctx["method"], ctx.get("score"), line)
        elif k in ("quantity", "unit_ambiguous"):
            product = self.product(ctx["sku"])
            qr = convert(phrase or "", product)
            if qr.qty_base is None or UNIT_CONFLICT in qr.flags or UNIT_AMBIGUOUS in qr.flags:
                self.ask(order, Q.Issue(k, q.question_key, data.get("facts", {}), [], ctx))  # still unclear
            else:
                self.place(order, product, qr.qty_base, (qr.display_qty, qr.unit_label or product.sale_unit),
                           ctx["method"], ctx.get("score"), line)
        elif k == "substitute":
            if key == "yes":
                self.place(order, self.product(ctx["sub_sku"]), ctx["qty_base"], tuple(ctx["display"]) if
                           ctx["display"][0] else None, ctx["method"], ctx.get("score"), line,
                           substituted_from=ctx["sku"], sanity_ok=True)
        elif k == "exceeds_stock":
            if key == "take" and ctx.get("available", 0) > 0:
                self.place(order, self.product(ctx["sku"]), ctx["available"], None, ctx["method"],
                           ctx.get("score"), line, substituted_from=ctx.get("substituted_from"), sanity_ok=True)
        elif k == "history_confirm":
            if key == "yes":
                for h in ctx.get("lines", []):
                    hl = HistoryLine(h["sku"], h["qty_base"], h["display_qty"], h["display_unit"], "", utcnow())
                    self.place(order, self.product(h["sku"]), hl.qty_base, (hl.display_qty, hl.display_unit),
                               "history", None, {"raw_span": None})
            else:
                self.ask_what_change(order)
                return
        elif k == "credit_limit":
            if key == "cash":
                order.payment_mode = "cash"
                self.s.add(order)
            elif key == "reduce":
                self.ask_what_change(order)
                return
            else:
                self.route_owner(["CREDIT_LIMIT_EXCEEDED"], "credit", order,
                                 proposed={"action": "approve_credit", "total": data.get("facts", {}).get("total")})
                return
        self.advance(order)

    def ask_what_change(self, order: Order) -> None:
        Q.supersede(self.s, self.ctx.customer_id, ("confirm",))
        self.ask(order, Q.Issue("what_change", "ask_what_change", {"order_id": order.id}, [], affects_price=False))
        self.advance(order)

    def propose_history(self, intent: str, hint: str | None) -> None:
        hist = repeat_last(self.s, self.ctx.customer_id) if intent == "repeat_last" else \
            repeat_usual(self.s, self.ctx.customer_id)
        if not hist:
            self.say("ask_what_change", {"order_id": None, "no_history": True})
            return
        order = self.draft(hint)
        facts_lines = []
        for h in hist:
            p = self.product(h.sku)
            facts_lines.append({"name": p.name_en, "qty_display": f"{h.display_qty} {h.display_unit}".strip(),
                                "price": price_line(self.s, h.sku, h.qty_base).line_total_paisa})
        self.ask(order, Q.Issue("history_confirm", "ask_history_confirm", {"lines": facts_lines},
                                [Q.Opt("yes", "Haan, same"), Q.Opt("change", "Kuch change")],
                                {"lines": [h.__dict__ | {"ordered_at": None} for h in hist]}))
        self.advance(order)

    # ---------- outcomes ----------

    def confirm(self, order: Order) -> None:
        """Confirmation transaction (arch §5.2): guards, v1 with locked prices, stock moves, ledger."""
        lines = lines_of(self.s, order.id, 0)
        others = [q for q in Q.active(self.s, self.ctx.customer_id) if q.kind != "confirm"]
        if not lines or others:
            self.advance(order)
            return
        short = missing_for(self.s, [(ln.sku, ln.qty_base) for ln in lines])
        if short:  # stock moved since the summary: drop the short lines and ask about each again
            for ln in lines:
                if ln.sku in short:
                    self.s.delete(ln)
                    self.s.flush()
                    self.place(order, self.product(ln.sku), ln.qty_base, (ln.display_qty, ln.display_unit),
                               ln.match_method or "alias", ln.match_score, {"raw_span": ln.source_text})
            self.advance(order)
            return
        total = reprice_draft(self.s, order.id)
        credit = check_credit(self.s, self.customer, total, order.payment_mode or "credit")
        if not credit.ok:
            self.summarize(order)
            return
        version = order.current_version + 1
        snapshot(self.s, order.id, 0, version, "initial", "customer")
        moved = [(ln.sku, ln.qty_base) for ln in lines]
        confirm_moves(self.s, order.id, version, moved)
        post_sale(self.s, order.customer_id, order.id, version, total, order.payment_mode or "credit")
        clear_draft(self.s, order.id)
        order.current_version = version
        self.set_status(order, "confirmed")
        convo = get_convo(self.s, self.ctx.customer_id)
        convo.clarification_count = 0
        convo.active_order_id = None
        self.set_convo("idle")
        self.s.flush()
        self.span("confirmation_gate", {"order_id": order.id}, {"version": version, "total": total})
        self.say("order_confirmed", {"order_id": order.id, "version": version, "total": total},
                 attach=(order.id, version))
        skus = sorted({sku for sku, _ in moved})
        self.events.append(DomainEvent("stock_changed", {"skus": skus}))
        for sku in skus:
            status = stock_status(self.s, self.product(sku))
            if status != "OK":
                self.events.append(DomainEvent("low_stock", {"sku": sku, "status": status}))

    def cancel_order(self, order: Order) -> None:
        Q.supersede(self.s, self.ctx.customer_id)
        clear_draft(self.s, order.id)
        self.set_status(order, "cancelled")
        convo = get_convo(self.s, self.ctx.customer_id)
        convo.clarification_count = 0
        convo.active_order_id = None
        self.set_convo("idle")
        self.say("cancelled", {"order_id": order.id})

    def cancel_open(self) -> None:
        order = self.open_order()
        if order is None:
            self.say("sorry_retry")  # cancelling a confirmed order is U8
            return
        self.touched.add(order.id)
        self.cancel_order(order)

    def route_owner(self, flags: list[str], reason: str, order: Order | None, linked_order_id: str | None = None,
                    proposed: dict | None = None, items: list[str] | None = None) -> None:
        """Owner-routed flags (arch §10): one decision row carrying every flag + a holding reply, no promises.

        Pausing flags hold the open order for the owner; others (complaint, dispute, question) leave it running
        and re-send the pending question after the holding reply.
        """
        pause = bool(set(flags) & risk.PAUSING_FLAGS)
        target = linked_order_id or (order.id if order else None)
        parts = [", ".join(flags)]
        if items:
            parts.append("items: " + ", ".join(items))
        if target:
            parts.append(f"order {target}")
        if self.text:
            parts.append("customer said: " + (risk.redact(self.text) or ""))
        d = Decision(order_id=target, customer_id=self.ctx.customer_id, kind=flags[0], flags=flags,
                     summary_redacted=" | ".join(parts), proposed_action_json=proposed or {}, status="open")
        self.s.add(d)
        self.s.flush()
        self.flags += flags
        self.events.append(DomainEvent("decision_created", {"decision_id": d.id, "kind": flags[0], "flags": flags}))
        self.span("escalation_check", {"flags": flags}, {"decision_id": d.id, "pause": pause}, flags)
        self.say("holding_owner", {"reason": reason})
        if pause:
            if order is not None and order.status in PRE_CONFIRM:
                Q.supersede(self.s, self.ctx.customer_id)
                self.set_status(order, "owner_review")
            self.set_convo("awaiting_owner")
        else:
            self.resend_pending()

    def owner_intent(self, intent: str, lines: list) -> None:
        flag = OWNER_INTENTS[intent]
        skus, names = set(), []
        for line in lines:
            ld = _line_dict(line)
            m = match_item(self.s, ld.get("item") or "", self.ctx.customer_id, ld.get("brand"))
            picked = [m.sku] if m.sku else [c.sku for c in m.candidates if m.decision != UNKNOWN]
            for sku in picked:
                skus.add(sku)
                names.append(self.product(sku).name_en)
        linked = None
        if flag == "COMPLAINT":  # link the most recent real order containing the item (arch §10)
            o = risk.complaint_order(self.s, self.ctx.customer_id, skus)
            linked = o.id if o else None
        proposed = {"action": "review", "skus": sorted(skus)}
        if flag == "PRICE_DISPUTE":
            proposed["current_prices"] = {sku: current_price_paisa(self.s, sku) for sku in sorted(skus)}
        self.route_owner([flag], intent, self.open_order(), linked_order_id=linked, proposed=proposed, items=names)

    def new_number_credit(self, lines: list, hint: str, stated_rs: int | None) -> None:
        """Credit asked by a number the shop does not know (FR-6.4): capture the basket, route to the owner."""
        order = None
        total = 0
        if lines:
            order = self.draft(hint)
            for line in lines:
                self.add_line(order, _line_dict(line))
            total = reprice_draft(self.s, order.id)
        amount = max(total, (stated_rs or 0) * 100)
        flags = ["NEW_NUMBER_CREDIT"] + (["HIGH_VALUE_CREDIT"] if risk.high_value_credit(self.customer, amount)
                                         else [])
        self.route_owner(flags, "credit", order,
                         proposed={"action": "approve_credit", "total": total, "stated_amount_rs": stated_rs})

    def duplicate(self, lines: list[dict]) -> bool:
        """DUPLICATE_SUSPECT (FR-6.3): same basket / text / media within the window -> one yes/no question,
        and no second order unless the customer says so."""
        pairs = self.prematch(lines)
        target = risk.duplicate_target(self.s, self.ctx.customer_id, self.ctx.now,
                                       risk.content_hash(pairs) if pairs else None,
                                       self.ctx.raw_text_hash, self.ctx.media_sha256)
        if target is None:
            return False
        self.flags.append("DUPLICATE_SUSPECT")
        ago = int((self.ctx.now - risk._aware(target.updated_at)).total_seconds())
        q = Q.enqueue(self.s, self.ctx.customer_id, target.id, Q.Issue(
            "duplicate", "ask_duplicate", {"seconds_ago": max(ago, 0), "order_id": target.id},
            [Q.Opt("yes", "Haan, dobara"), Q.Opt("no", "Nahi")],
            {"lines": lines, "target_open": target.status in PRE_CONFIRM}))
        Q.mark_asked(self.s, q)
        self.set_convo("asking")
        self.touched.add(target.id)
        self.replies.append(self.plan_for(q))
        return True

    def prematch(self, lines: list[dict]) -> list[tuple[str, int]] | None:
        """(sku, qty_base) for each line if every line resolves without a question, else None."""
        pairs = []
        for line in lines:
            m = match_item(self.s, line.get("item") or "", self.ctx.customer_id, line.get("brand"),
                           bool(line.get("is_history_ref")))
            if m.decision not in (AUTO, SILENT):
                return None
            stated = line.get("quantity_text") or line.get("quantity") is not None
            if m.history_line and not stated:
                pairs.append((m.sku, m.history_line.qty_base))
                continue
            qr = line_quantity(line.get("quantity_text"), line.get("unit_text"), line.get("unit"),
                               line.get("quantity"), self.product(m.sku))
            if qr.qty_base is None:
                return None
            pairs.append((m.sku, qr.qty_base))
        return pairs or None

    def price_info(self, line: Any) -> None:
        ld = _line_dict(line)
        m = match_item(self.s, ld.get("item") or "", self.ctx.customer_id, ld.get("brand"))
        if m.sku is None:
            self.say("sorry_retry")
            return
        p = self.product(m.sku)
        self.say("price_info", {"item": {"name": p.name_en, "price": current_price_paisa(self.s, p.sku),
                                         "unit": p.sale_unit, "available": available_base(self.s, p.sku) > 0}})

    # ---------- taps ----------

    def run_interactive(self, interactive_id: str) -> None:
        parsed = Q.parse_option_id(interactive_id)
        q = self.s.get(PendingQuestion, parsed[0]) if parsed else None
        if (q is None or q.customer_id != self.ctx.customer_id or q.status != "asked"
                or parsed[1] not in Q.option_keys(q)):
            # Stale or foreign tap (e.g. an old Confirm button): never act on it; show what is current.
            self.flags.append("STALE_TAP")
            self.resend_pending()
            if not self.replies:
                self.say("sorry_retry")
            return
        self.apply(q, parsed[1])
