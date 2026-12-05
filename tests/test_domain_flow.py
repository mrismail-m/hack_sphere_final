"""U6: end-to-end domain flow without any LLM (FR-0.x, FR-2.3, FR-4.1, D-019).

`Extraction` belongs to Adeel's pipeline; these tests use a local stand-in with the same field names
(agents.md §8), so the domain is tested on its own.
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlmodel import Session, select

from backend.app.domain import engine
from backend.app.domain.confirm import is_pure_confirmation
from backend.app.domain.ledger import balance_paisa
from backend.app.domain.queries import get_board
from backend.app.domain.stock import available_base
from backend.app.models import Customer, Order, OrderLine, OrderVersion


@dataclass
class Line:
    raw_span: str
    item: str
    quantity: float | None = None
    quantity_text: str | None = None
    unit: str = "unknown"
    unit_text: str | None = None
    brand: str | None = None
    is_history_ref: bool = False
    confidence: float = 0.9


@dataclass
class Answer:
    kind: str
    option_index: int | None = None
    quantity: float | None = None
    unit: str | None = None
    text: str | None = None


@dataclass
class Extraction:
    intent: str
    lines: list = field(default_factory=list)
    edits: list = field(default_factory=list)
    answer_to_pending: Answer | None = None
    transcript: str | None = None
    intent_confidence: float = 0.9
    payment_hint: str = "unknown"
    stated_amount_rs: int | None = None
    language: str = "roman_urdu"


SAMPLE = Extraction("new_order", [
    Line("2 kg chawal", "chawal", 2, "2", "kg", "kg"),
    Line("dedh dozen anday", "anday", 1.5, "dedh", "dozen", "dozen"),
    Line("wohi doodh", "doodh", None, None, "unknown", None, is_history_ref=True),
])


def ctx(cid: str, text: str | None = None, input_type: str = "text") -> engine.TurnContext:
    return engine.TurnContext(cid, "sim", "trace-test", "roman_urdu", datetime.now(timezone.utc), input_type,
                              raw_text=text)


def tariq(db) -> str:
    with Session(db) as s:
        return s.exec(select(Customer).where(Customer.credit_limit_paisa > 0)).one().id


def asks(result) -> list:
    return [p for p in result.replies if p.template_key.startswith("ask_") or p.template_key == "confirm_summary"]


def tap(cid: str, plan, key: str):
    opt = next(o for o in plan.options if o.id.endswith(":" + key))
    return engine.handle_interactive(ctx(cid, input_type="interactive"), opt.id)


def test_seed_order_substitute_then_confirm(seeded_db):
    cid = tariq(seeded_db)
    r1 = engine.handle_extraction(ctx(cid), SAMPLE)
    assert len(asks(r1)) == 1
    q = r1.replies[-1]
    assert q.template_key == "ask_substitute" and len(q.options) == 2
    assert q.facts["diff"] == -2000

    r2 = tap(cid, q, "yes")
    summary = r2.replies[-1]
    assert summary.template_key == "confirm_summary" and len(asks(r2)) == 1
    assert summary.facts["total"] == 145000
    assert summary.facts["balance_after"] == 265000

    r3 = tap(cid, summary, "confirm")
    done = r3.replies[-1]
    assert done.template_key == "order_confirmed" and done.attach_invoice == (done.facts["order_id"], 1)
    with Session(seeded_db) as s:
        order = s.get(Order, done.facts["order_id"])
        assert order.status == "confirmed" and order.current_version == 1
        assert s.get(OrderVersion, (order.id, 1)).total_paisa == 145000
        lines = s.exec(select(OrderLine).where(OrderLine.order_id == order.id, OrderLine.version == 1)).all()
        assert {ln.sku for ln in lines} == {"RICE-01", "EGG-01", "MILK-02"}
        assert next(ln for ln in lines if ln.sku == "MILK-02").substituted_from_sku == "MILK-01"
        assert available_base(s, "RICE-01") == 43000
        assert available_base(s, "EGG-01") == 162
        assert available_base(s, "MILK-02") == 23
        assert balance_paisa(s, cid) == 265000
    board = get_board()
    assert done.facts["order_id"] in [c["order_id"] for c in board["new"]]


def test_stale_confirm_tap_does_nothing(seeded_db):
    cid = tariq(seeded_db)
    q = engine.handle_extraction(ctx(cid), SAMPLE).replies[-1]
    summary = tap(cid, q, "yes").replies[-1]
    tap(cid, summary, "confirm")
    again = tap(cid, summary, "confirm")  # same old button
    assert "STALE_TAP" in again.flags
    with Session(seeded_db) as s:
        assert len(s.exec(select(OrderVersion)).all()) == 2  # imported history v1 + this order v1 only


def test_yes_but_is_not_a_confirmation(seeded_db):
    assert is_pure_confirmation("haan")
    assert is_pure_confirmation("Haan bhai theek hai bhej dein")
    assert not is_pure_confirmation("haan lekin rice 5 kg")
    assert not is_pure_confirmation("")

    cid = tariq(seeded_db)
    q = engine.handle_extraction(ctx(cid), SAMPLE).replies[-1]
    tap(cid, q, "yes")
    # LLM says "answer: yes" and also sees a new quantity: must become an edit, not a confirm
    yes_but = Extraction("answer", [Line("rice 5 kg", "rice", 5, "5", "kg", "kg")], answer_to_pending=Answer("yes"))
    r = engine.handle_extraction(ctx(cid, "haan lekin rice 5 kg"), yes_but)
    assert not any(p.template_key == "order_confirmed" for p in r.replies)
    assert r.replies[-1].template_key == "confirm_summary"
    rice = next(ln for ln in r.replies[-1].facts["lines"] if ln["qty_display"].endswith("kg"))
    assert rice["qty_display"] == "5 kg"  # the edit set the quantity, it did not add 5 kg more
    with Session(seeded_db) as s:
        assert s.exec(select(Order).where(Order.status == "confirmed")).all() == []
    # a pure "haan" text then confirms
    r2 = engine.handle_extraction(ctx(cid, "haan"), Extraction("answer", answer_to_pending=Answer("yes")))
    assert r2.replies[-1].template_key == "order_confirmed"


def test_never_more_than_one_question(seeded_db):
    # new number: unknown item + ambiguous rice + unit conflict on eggs -> still one question per reply
    cid, _ = engine.resolve_customer("+923219876543", "sim")
    ex = Extraction("new_order", [Line("chawal", "chawal", 2, "2", "kg", "kg"),
                                  Line("2 anday", "anday", 2, "2", "unknown", None),
                                  Line("sabun", "sabun", 1, "1", "piece", None)])
    r = engine.handle_extraction(ctx(cid), ex)
    assert len(asks(r)) == 1
    for _ in range(6):
        if not asks(r):  # handed to the owner (new-number credit / clarification cap)
            break
        plan = asks(r)[0]
        if plan.template_key == "confirm_summary":
            break
        r = engine.handle_interactive(ctx(cid, input_type="interactive"), plan.options[0].id)
        assert len(asks(r)) <= 1


def test_new_number_credit_cannot_auto_confirm(seeded_db):
    cid, is_new = engine.resolve_customer("+923001112222", "sim")
    assert is_new and engine.resolve_customer("+923001112222", "sim") == (cid, False)
    r = engine.handle_extraction(ctx(cid), Extraction("new_order", [Line("cheeni", "cheeni", 1, "1", "kg", "kg")]))
    assert r.replies[0].template_key == "greeting_consent"
    # D-017: limit 0 and unknown -> owner decides; nothing is extended automatically
    assert r.replies[-1].template_key == "holding_owner" and "NEW_NUMBER_CREDIT" in r.flags


def test_text_answers_bind_to_the_question_on_screen(seeded_db):
    cid = tariq(seeded_db)
    engine.handle_extraction(ctx(cid), SAMPLE)
    r = engine.handle_extraction(ctx(cid, "haan"), Extraction("answer", answer_to_pending=Answer("yes")))
    assert r.replies[-1].template_key == "confirm_summary"


def test_unit_conflict_offers_both_prices(seeded_db):
    cid = tariq(seeded_db)
    r = engine.handle_extraction(ctx(cid), Extraction("new_order", [Line("2 anday", "anday", 2, "2")]))
    q = r.replies[-1]
    assert q.template_key == "ask_unit_conflict"
    assert {q.facts["a"]["price"], q.facts["b"]["price"]} == {6000, 72000}
    s = tap(cid, q, "b").replies[-1]
    assert s.template_key == "confirm_summary" and s.facts["total"] == 72000
