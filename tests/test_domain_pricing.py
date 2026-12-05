"""U5: pricing, stock, credit, ledger against the seed files (arch §9.2 worked sample, FR-4.x)."""
from sqlmodel import Session, select

from backend.app.domain.credit import check_credit, is_new_number
from backend.app.domain.ledger import balance_paisa, post_sale, record_payment, repost_edit, reverse_sale
from backend.app.domain.pricing import find_substitutes, price_line, price_order, substitute_diff
from backend.app.domain.stock import available_base, cancel_moves, confirm_moves, edit_moves, missing_for
from backend.app.models import Customer, Product

SAMPLE = [("RICE-01", 2000), ("EGG-01", 18), ("MILK-02", 1)]  # 2 kg rice, 1.5 dozen eggs, 1 Tarang


def _tariq(s: Session) -> Customer:
    return s.exec(select(Customer)).one()


def test_seed_scenario_totals_1450_and_fits_credit(seeded_db):
    with Session(seeded_db) as s:
        priced, total = price_order(s, SAMPLE)
        assert [p.line_total_paisa for p in priced] == [64000, 54000, 27000]
        assert priced[1].pricing_rule == "piece"
        assert total == 145000
        check = check_credit(s, _tariq(s), total, "credit")
        assert check.ok and check.balance_before_paisa == 120000 and check.balance_after_paisa == 265000
        assert check.balance_after_paisa <= 500000


def test_bulk_applies_to_all_units(seeded_db):
    with Session(seeded_db) as s:
        twelve = price_line(s, "RICE-01", 12000)
        assert twelve.line_total_paisa == 360000 and twelve.pricing_rule == "bulk>=10kg"
        assert twelve.saving_paisa == 24000
        assert price_line(s, "RICE-01", 8000).line_total_paisa == 256000
        # bulk scope = SKU total across the order: 6 kg + 6 kg lines both get the tier
        priced, total = price_order(s, [("RICE-01", 6000), ("RICE-01", 6000)])
        assert total == 360000 and all(p.pricing_rule.startswith("bulk") for p in priced)


def test_line_rounding_half_up_to_rupee(seeded_db):
    with Session(seeded_db) as s:
        assert price_line(s, "SUG-01", 250).line_total_paisa == 3900  # 38.75 -> 39


def test_whole_dozens_use_dozen_price(seeded_db):
    with Session(seeded_db) as s:
        assert price_line(s, "EGG-01", 24).line_total_paisa == 72000
        assert price_line(s, "EGG-01", 2).line_total_paisa == 6000


def test_substitute_is_same_group_in_stock_with_exact_diff(seeded_db):
    with Session(seeded_db) as s:
        assert find_substitutes(s, "MILK-01", 1, _tariq(s).id) == ["MILK-02"]
        diff = substitute_diff(s, "MILK-01", "MILK-02", 1)
        assert diff.unit_diff_paisa == -2000 and diff.line_diff_paisa == -2000


def test_stock_after_confirming(seeded_db):
    with Session(seeded_db) as s:
        assert missing_for(s, SAMPLE) == {}
        assert missing_for(s, [("MILK-01", 1)]) == {"MILK-01": 1}
        confirm_moves(s, "ORD-T1", 1, SAMPLE)
        s.flush()
        assert available_base(s, "RICE-01") == 43000
        assert available_base(s, "EGG-01") == 162
        assert available_base(s, "MILK-02") == 23


def test_edit_and_cancel_move_only_deltas(seeded_db):
    with Session(seeded_db) as s:
        confirm_moves(s, "ORD-T1", 1, SAMPLE)
        v2 = [("RICE-01", 5000), ("MILK-02", 1)]  # rice 5 kg, eggs removed
        assert edit_moves(s, "ORD-T1", 2, SAMPLE, v2) == {"RICE-01": -3000, "EGG-01": 18}
        s.flush()
        assert available_base(s, "RICE-01") == 40000 and available_base(s, "EGG-01") == 180
        assert available_base(s, "MILK-02") == 23
        cancel_moves(s, "ORD-T1", 2, v2)
        s.flush()
        assert available_base(s, "RICE-01") == 45000 and available_base(s, "MILK-02") == 24


def test_ledger_sale_edit_payment(seeded_db):
    with Session(seeded_db) as s:
        c = _tariq(s)
        post_sale(s, c.id, "ORD-T1", 1, 145000, "credit")
        s.flush()
        assert balance_paisa(s, c.id) == 265000
        _, v2_total = price_order(s, [("RICE-01", 5000), ("MILK-02", 1)])
        assert v2_total == 187000
        repost_edit(s, c.id, "ORD-T1", 1, 145000, 2, v2_total, "credit")
        s.flush()
        assert balance_paisa(s, c.id) == 307000
        assert check_credit(s, c, v2_total, "credit", old_total_paisa=v2_total).balance_after_paisa == 307000
        reverse_sale(s, c.id, "ORD-T1", 2, v2_total, "credit")
        record_payment(s, c.id, 20000, "owner")
        s.flush()
        assert balance_paisa(s, c.id) == 100000


def test_cash_sale_leaves_balance_alone(seeded_db):
    with Session(seeded_db) as s:
        c = _tariq(s)
        post_sale(s, c.id, "ORD-T2", 1, 50000, "cash")
        s.flush()
        assert balance_paisa(s, c.id) == 120000
        assert check_credit(s, c, 10_000_000, "cash").ok


def test_credit_limit_exceeded(seeded_db):
    with Session(seeded_db) as s:
        c = _tariq(s)
        assert not check_credit(s, c, c.credit_limit_paisa, "credit").ok


def test_new_number_rule(seeded_db):
    with Session(seeded_db) as s:
        assert is_new_number(None)
        assert not is_new_number(_tariq(s))  # owner gave a credit limit in the data
        stranger = Customer(id="C-x", phone_e164="+920000000000", phone_masked="x", credit_limit_paisa=0)
        assert is_new_number(stranger)


def test_new_price_file_is_used_for_new_lines(seeded_db, tmp_path):
    from backend.app.importer.loader import import_file

    path = tmp_path / "prices.csv"
    path.write_text("sku,price\nSUG-01,160\n", encoding="utf-8")
    assert import_file("prices", path).rows_err == 0
    with Session(seeded_db) as s:
        assert price_line(s, "SUG-01", 1000).line_total_paisa == 16000
        assert s.get(Product, "SUG-01") is not None
