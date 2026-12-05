"""U8: edits after confirmation, versions, packed blocking, Undo (FR-5.x, D-013, D-014, arch §9.2)."""
from dataclasses import dataclass

from sqlmodel import Session, select

from backend.app.domain import engine
from backend.app.domain.fsm import transition_order
from backend.app.domain.ledger import balance_paisa
from backend.app.domain.stock import available_base
from backend.app.models import Customer, Decision, Order, OrderLine, OrderVersion
from tests.test_domain_flow import SAMPLE, Extraction, Line, ctx, tap, tariq


@dataclass
class Edit:
    op: str
    target: str | None = None
    quantity: float | None = None
    quantity_text: str | None = None
    unit: str | None = None
    delivery_when: str | None = None


RICE_5_NO_EGGS = Extraction("edit_order", edits=[Edit("set_quantity", "rice", 5, "5", "kg"), Edit("remove", "eggs")])


def confirmed_sample(db) -> tuple[str, str]:
    cid = tariq(db)
    q = engine.handle_extraction(ctx(cid), SAMPLE).replies[-1]
    summary = tap(cid, q, "yes").replies[-1]
    order_id = tap(cid, summary, "confirm").replies[-1].facts["order_id"]
    return cid, order_id


def test_edit_makes_v2_with_affected_lines_only(seeded_db):
    cid, order_id = confirmed_sample(seeded_db)
    r = engine.handle_extraction(ctx(cid, "rice 5 kg kar dein aur anday hata dein"), RICE_5_NO_EGGS)
    plan = r.replies[-1]
    assert plan.template_key == "v2_diff" and plan.attach_invoice == (order_id, 2)
    f = plan.facts
    assert f["version"] == 2 and f["total_before"] == 145000 and f["total_after"] == 187000 and f["delta"] == 42000
    assert [c["sku"] for c in f["changed"]] == ["RICE-01"] and f["changed"][0]["qty_display"] == "5 kg"
    assert [c["sku"] for c in f["removed"]] == ["EGG-01"]
    assert [c["sku"] for c in f["unchanged"]] == ["MILK-02"] and f["unchanged"][0]["line_total"] == 27000
    assert f["balance_after"] == 307000
    assert [o.label for o in plan.options] == ["Theek hai", "Undo"]
    with Session(seeded_db) as s:
        order = s.get(Order, order_id)
        assert order.status == "confirmed" and order.current_version == 2
        v2 = s.get(OrderVersion, (order_id, 2))
        assert v2.total_paisa == 187000 and v2.diff_json["removed"][0]["sku"] == "EGG-01"
        assert s.get(OrderVersion, (order_id, 1)).total_paisa == 145000  # v1 untouched
        tarang = s.exec(select(OrderLine).where(OrderLine.order_id == order_id, OrderLine.version == 2,
                                                OrderLine.sku == "MILK-02")).one()
        assert tarang.line_total_paisa == 27000  # locked price kept
        assert available_base(s, "RICE-01") == 40000
        assert available_base(s, "EGG-01") == 180
        assert available_base(s, "MILK-02") == 23
        assert balance_paisa(s, cid) == 307000


def test_undo_returns_to_v1_totals(seeded_db):
    cid, order_id = confirmed_sample(seeded_db)
    v2 = engine.handle_extraction(ctx(cid), RICE_5_NO_EGGS).replies[-1]
    r = tap(cid, v2, "undo")
    plan = r.replies[-1]
    assert plan.template_key == "v2_diff" and plan.facts["version"] == 3 and plan.facts["undo"]
    assert plan.facts["total_after"] == 145000
    with Session(seeded_db) as s:
        assert s.get(Order, order_id).current_version == 3
        assert s.get(OrderVersion, (order_id, 3)).total_paisa == 145000
        assert available_base(s, "RICE-01") == 43000 and available_base(s, "EGG-01") == 162
        assert balance_paisa(s, cid) == 265000


def test_no_reply_means_v2_stands(seeded_db):
    cid, order_id = confirmed_sample(seeded_db)
    v2 = engine.handle_extraction(ctx(cid), RICE_5_NO_EGGS).replies[-1]
    engine.handle_extraction(ctx(cid), Extraction("greeting"))  # customer moves on
    again = tap(cid, v2, "undo")  # a late Undo on a superseded message must not act
    assert "STALE_TAP" in again.flags
    with Session(seeded_db) as s:
        assert s.get(Order, order_id).current_version == 2


def test_packed_order_edit_is_blocked_and_goes_to_owner(seeded_db):
    cid, order_id = confirmed_sample(seeded_db)
    with Session(seeded_db) as s:
        transition_order(s, s.get(Order, order_id), "packed")
        s.commit()
    r = engine.handle_extraction(ctx(cid, "kal deliver kar dein"),
                                 Extraction("edit_order", edits=[Edit("change_delivery", delivery_when="tomorrow")]))
    plan = r.replies[-1]
    assert plan.template_key == "edit_blocked_packed" and plan.facts["order_id"] == order_id
    assert "EDIT_AFTER_PACKED" in r.flags
    with Session(seeded_db) as s:
        order = s.get(Order, order_id)
        assert order.status == "packed" and order.current_version == 1 and order.delivery_date is None
        d = s.exec(select(Decision).where(Decision.kind == "EDIT_AFTER_PACKED")).one()
        assert d.order_id == order_id and d.proposed_action_json["delivery_date"]


def test_delivery_change_before_packing(seeded_db):
    cid, order_id = confirmed_sample(seeded_db)
    r = engine.handle_extraction(ctx(cid), Extraction("edit_order",
                                                      edits=[Edit("change_delivery", delivery_when="kal")]))
    f = r.replies[-1].facts
    assert f["version"] == 2 and f["delta"] == 0 and f["delivery_after"] and f["delivery_before"] is None
    with Session(seeded_db) as s:
        assert s.get(OrderVersion, (order_id, 2)).reason == "delivery_change"


def test_edit_crossing_bulk_threshold_reprices_that_line(seeded_db):
    cid, order_id = confirmed_sample(seeded_db)
    with Session(seeded_db) as s:  # room on the credit limit so the edit itself is what we test
        c = s.get(Customer, cid)
        c.credit_limit_paisa = 2_000_000
        s.add(c)
        s.commit()
    r = engine.handle_extraction(ctx(cid), Extraction("edit_order", edits=[Edit("set_quantity", "rice", 12, "12",
                                                                                "kg")]))
    rice = r.replies[-1].facts["changed"][0]
    assert rice["line_total"] == 360000  # 12 x bulk price on every kg


def test_edit_over_credit_limit_goes_to_owner_unchanged(seeded_db):
    cid, order_id = confirmed_sample(seeded_db)
    r = engine.handle_extraction(ctx(cid), Extraction("edit_order", edits=[Edit("set_quantity", "rice", 12, "12",
                                                                                "kg")]))
    assert "CREDIT_LIMIT_EXCEEDED" in r.flags and r.replies[-1].template_key == "holding_owner"
    with Session(seeded_db) as s:
        assert s.get(Order, order_id).current_version == 1


def test_edit_beyond_stock_offers_what_is_left(seeded_db):
    cid, order_id = confirmed_sample(seeded_db)
    r = engine.handle_extraction(ctx(cid), Extraction("edit_order", edits=[Edit("set_quantity", "tarang", 50, "50",
                                                                                "pack")]))
    q = r.replies[-1]
    assert q.template_key == "ask_exceeds_stock" and q.facts["available"]["qty_display"] == "24 pack"
    with Session(seeded_db) as s:
        assert s.get(Order, order_id).current_version == 1  # unchanged until they answer


def test_cancel_confirmed_reverses_stock_and_ledger(seeded_db):
    cid, order_id = confirmed_sample(seeded_db)
    r = engine.handle_extraction(ctx(cid), Extraction("cancel_order"))
    assert r.replies[-1].template_key == "cancelled"
    with Session(seeded_db) as s:
        assert s.get(Order, order_id).status == "cancelled"
        assert available_base(s, "RICE-01") == 45000 and available_base(s, "MILK-02") == 24
        assert balance_paisa(s, cid) == 120000


def test_lines_sent_as_edit_set_quantity(seeded_db):
    cid, order_id = confirmed_sample(seeded_db)
    r = engine.handle_extraction(ctx(cid), Extraction("edit_order", [Line("chawal 5 kg", "chawal", 5, "5", "kg",
                                                                          "kg")]))
    assert r.replies[-1].template_key == "v2_diff"
    assert r.replies[-1].facts["changed"][0]["qty_display"] == "5 kg"
