"""U9: owner actions, correction learning, dashboard read models (FR-7.4-7.6, RB-2, RB-5)."""
from datetime import datetime, timezone

from sqlmodel import Session, select

from backend.app.domain import engine, queries
from backend.app.models import Alias, Correction, Customer, Decision, Order, OrderVersion
from tests.test_domain_edits import Edit, confirmed_sample
from tests.test_domain_flow import Extraction, Line, ctx, tap, tariq

CHAWAL = Extraction("new_order", [Line("2 kg chawal", "chawal", 2, "2", "kg", "kg")])


def open_decision(db, kind: str) -> Decision:
    with Session(db) as s:
        return s.exec(select(Decision).where(Decision.kind == kind, Decision.status == "open")).one()


def test_owner_correction_is_learned_and_replayed_without_question(seeded_db):
    cid = tariq(seeded_db)
    first = engine.handle_extraction(ctx(cid), CHAWAL).replies[-1]
    assert first.facts["lines"][0]["name"] != ""  # history picked the usual rice
    with Session(seeded_db) as s:  # the owner reviews it and says this customer means the other rice
        order = s.exec(select(Order).where(Order.customer_id == cid, Order.channel != "import")).one()
        s.add(Decision(order_id=order.id, customer_id=cid, kind="LOW_CONFIDENCE", flags=["LOW_CONFIDENCE"]))
        s.commit()
    d = open_decision(seeded_db, "LOW_CONFIDENCE")
    r = engine.owner_correct(d.id, {"alias": "chawal", "sku": "RICE-02", "wrong_sku": "RICE-01"}, "owner")
    assert r.replies[0].template_key == "owner_result" and r.replies[0].facts["customer_id"] == cid
    with Session(seeded_db) as s:
        assert s.get(Decision, d.id).status == "corrected"
        assert s.exec(select(Correction)).one().corrected_json["sku"] == "RICE-02"
    tap(cid, r.replies[-1], "cancel")  # start fresh, then replay the same message
    replay = engine.handle_extraction(ctx(cid), CHAWAL).replies[-1]
    assert replay.template_key == "confirm_summary"  # no question
    line = replay.facts["lines"][0]
    assert line["match_method"] == "owner_alias" and "Sella" in line["name"]


def test_same_correction_for_two_customers_becomes_global(seeded_db):
    from backend.app.domain.matching import learn_alias

    a, _ = engine.resolve_customer("+923001110001", "sim")
    b, _ = engine.resolve_customer("+923001110002", "sim")
    with Session(seeded_db) as s:
        learn_alias(s, a, "chawal", "RICE-02", None, "owner")
        assert not s.exec(select(Alias).where(Alias.source == "auto")).all()
        learn_alias(s, b, "chawal", "RICE-02", None, "owner")
        glob = s.exec(select(Alias).where(Alias.source == "auto")).one()
        assert glob.customer_id is None and glob.sku == "RICE-02"


def test_approving_new_number_credit_continues_to_confirmation(seeded_db):
    cid, _ = engine.resolve_customer("+923001234000", "sim")
    r = engine.handle_extraction(ctx(cid), Extraction("new_order", [Line("1 kg cheeni", "cheeni", 1, "1", "kg",
                                                                         "kg")]))
    assert r.replies[-1].template_key == "holding_owner"
    d = open_decision(seeded_db, "NEW_NUMBER_CREDIT")
    approved = engine.owner_approve(d.id, "owner")
    keys = [p.template_key for p in approved.replies]
    assert keys == ["owner_result", "confirm_summary"]
    assert all(p.facts["customer_id"] == cid for p in approved.replies)
    done = tap(cid, approved.replies[-1], "confirm").replies[-1]
    assert done.template_key == "order_confirmed"
    with Session(seeded_db) as s:
        assert s.get(Order, done.facts["order_id"]).status == "confirmed"
    assert engine.owner_approve(d.id, "owner").flags == ["DECISION_ALREADY_RESOLVED"]


def test_reject_closes_the_held_order(seeded_db):
    cid, _ = engine.resolve_customer("+923001234111", "sim")
    engine.handle_extraction(ctx(cid), Extraction("new_order", [Line("1 kg cheeni", "cheeni", 1, "1", "kg", "kg")]))
    d = open_decision(seeded_db, "NEW_NUMBER_CREDIT")
    r = engine.owner_reject(d.id, "owner", "Cash on delivery only")
    assert r.replies[-1].template_key == "owner_result" and r.replies[-1].facts["outcome"] == "rejected"
    with Session(seeded_db) as s:
        assert s.get(Order, d.order_id).status == "rejected"


def test_owner_approves_change_requested_after_packing(seeded_db):
    cid, order_id = confirmed_sample(seeded_db)
    assert engine.set_order_status(order_id, "packed", "owner").flags == []
    engine.handle_extraction(ctx(cid), Extraction("edit_order", edits=[Edit("change_delivery",
                                                                            delivery_when="tomorrow")]))
    d = open_decision(seeded_db, "EDIT_AFTER_PACKED")
    r = engine.owner_approve(d.id, "owner")
    assert r.replies[-1].template_key == "v2_diff" and r.replies[-1].facts["delivery_after"]
    assert not r.replies[-1].options  # owner's decision: no Undo for the customer
    with Session(seeded_db) as s:
        order = s.get(Order, order_id)
        assert order.status == "packed" and order.current_version == 2 and order.delivery_date is not None
        assert s.get(OrderVersion, (order_id, 2)).reason == "owner_edit"


def test_status_moves_are_guarded(seeded_db):
    cid, order_id = confirmed_sample(seeded_db)
    assert engine.set_order_status(order_id, "delivered", "owner").flags == ["ILLEGAL_TRANSITION"]
    assert engine.set_order_status(order_id, "packed", "owner").events[0].payload["status"] == "packed"
    with Session(seeded_db) as s:
        before = s.get(Customer, cid).completed_orders
    engine.set_order_status(order_id, "delivered", "owner")
    with Session(seeded_db) as s:
        assert s.get(Order, order_id).status == "delivered"
        assert s.get(Customer, cid).completed_orders == before + 1
    assert engine.set_order_status("ORD-9999", "packed", "owner").flags == ["ORDER_NOT_FOUND"]


def test_get_stock_shows_out_of_stock(seeded_db):
    stock = {row["sku"]: row for row in queries.get_stock()}
    assert stock["MILK-01"]["status"] == "OUT" and stock["MILK-01"]["available_base"] == 0
    assert stock["RICE-01"]["status"] == "OK" and stock["RICE-01"]["available_display"] == "45 kg"


def test_order_detail_decisions_and_daily_summary(seeded_db):
    cid, order_id = confirmed_sample(seeded_db)
    engine.handle_extraction(ctx(cid), Extraction("edit_order", edits=[Edit("remove", "eggs")]))
    detail = queries.get_order_detail(order_id)
    assert [v["version"] for v in detail["versions"]] == [1, 2]
    assert detail["versions"][1]["diff"]["removed"][0]["sku"] == "EGG-01"
    assert detail["customer"]["phone_masked"].startswith("+92-") and "5550192" not in str(detail)
    assert {m["reason"] for m in detail["stock_moves"]} == {"order_confirm", "order_edit"}
    assert detail["ledger"]

    engine.handle_extraction(ctx(cid, "anday ganday nikle, shikayat hai"), Extraction("complaint",
                                                                                     [Line("anday", "anday")]))
    queue = queries.list_decisions()
    assert queue[0]["kind"] == "COMPLAINT" and queue[0]["order"]["order_id"] == order_id
    assert queue[0]["customer"]["phone_masked"]

    summary = queries.get_daily_summary(datetime.now(timezone.utc).date())
    assert summary["orders_confirmed"] == 1
    assert summary["sales_paisa"] == detail["versions"][1]["total_paisa"]
    assert summary["credit_paisa"] == summary["sales_paisa"] and summary["decisions_open"] == 1
