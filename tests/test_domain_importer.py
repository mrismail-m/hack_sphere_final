"""U2: importer + seed. Data comes from seed/ files; the test never names prices or SKUs in app code."""
import csv
import shutil
from pathlib import Path

import pytest
from sqlmodel import Session, select

from backend.app.domain.ledger import balance_paisa
from backend.app.domain.stock import available_base
from backend.app.importer.loader import import_file, reset_customer
from backend.app.importer.schemas import UnitDef, normalize_phone, parse_bulk_rule, parse_qty
from backend.app.models import BulkRule, Customer, Order, OrderLine, Price, Product

SEED = Path(__file__).resolve().parents[1] / "seed"
KG, PACK, DOZEN = UnitDef("g", 1000), UnitDef("pack", 1), UnitDef("piece", 12)


def _price(s: Session, sku: str) -> int:
    return s.exec(select(Price).where(Price.sku == sku).order_by(Price.effective_from.desc(), Price.id.desc())).first().price_paisa


def _seed_rows(name: str) -> list[dict]:
    with (SEED / name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def test_seed_loads_catalog_customer_and_history(seeded_db):
    customer_rows = _seed_rows("customers.csv")
    with Session(seeded_db) as s:
        assert len(s.exec(select(Product)).all()) == len(_seed_rows("products.csv"))
        customers = s.exec(select(Customer)).all()
        assert len(customers) == len(customer_rows)
        c = customers[0]
        assert c.phone_e164 == normalize_phone(customer_rows[0]["phone"])
        assert balance_paisa(s, c.id) == int(customer_rows[0]["balance"]) * 100  # from the ledger
        orders = s.exec(select(Order).where(Order.customer_id == c.id)).all()
        assert len(orders) == 1 and orders[0].status == "delivered" and orders[0].current_version == 1
        lines = s.exec(select(OrderLine).where(OrderLine.order_id == orders[0].id)).all()
        assert len(lines) == len(_seed_rows("order_history.csv"))
        # group keys come from shared aliases, not code
        groups = [p.group_key for p in s.exec(select(Product)).all()]
        assert any(groups.count(g) > 1 for g in groups if g)


def test_changed_catalog_is_imported_not_hardcoded(seeded_db, tmp_path):
    rows = _seed_rows("products.csv")
    target = rows[0]
    new_price = int(target["price"]) + 17
    new_stock_qty = int(target["stock"].split()[0]) + 5
    target["price"] = str(new_price)
    target["stock"] = f"{new_stock_qty} {target['stock'].split()[1]}"
    path = tmp_path / "products.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    report = import_file("products", path)
    assert report.rows_err == 0
    with Session(seeded_db) as s:
        p = s.get(Product, target["sku"])
        assert _price(s, p.sku) == new_price * 100
        assert available_base(s, p.sku) == new_stock_qty * p.base_per_sale_unit


def test_malformed_row_is_reported_not_crashed(seeded_db, tmp_path):
    path = tmp_path / "products.csv"
    shutil.copy(SEED / "products.csv", path)
    with path.open("a", encoding="utf-8") as f:
        f.write("BAD-01,Broken Item,x,kg,not-a-price,,5 kg\n")
        f.write("BAD-02,Other Item,y,furlongs,100,,5\n")
    report = import_file("products", path)
    assert report.rows_err == 2
    assert report.rows_ok == len(_seed_rows("products.csv"))
    assert {e["row"] for e in report.errors} == {len(_seed_rows("products.csv")) + 2, len(_seed_rows("products.csv")) + 3}


def test_reset_customer_restores_imported_state(seeded_db):
    phone = _seed_rows("customers.csv")[0]["phone"]
    first = reset_customer(phone)
    assert all(r.rows_err == 0 for r in first)
    with Session(seeded_db) as s:
        c = s.exec(select(Customer)).one()
        assert balance_paisa(s, c.id) == int(_seed_rows("customers.csv")[0]["balance"]) * 100
        assert len(s.exec(select(Order).where(Order.customer_id == c.id)).all()) == 1


def test_bulk_rule_parsing():
    assert parse_bulk_rule("10+ kg: Rs 300/kg", KG) == ([(10000, 30000)], None)
    assert parse_bulk_rule("12+ packs: Rs 280/pack", PACK) == ([(12, 28000)], None)
    assert parse_bulk_rule("None (Rs 30/egg)", DOZEN) == ([], 3000)
    assert parse_bulk_rule("", KG) == ([], None)
    with pytest.raises(ValueError):
        parse_bulk_rule("cheap on fridays", KG)


def test_stock_and_phone_parsing():
    assert parse_qty("45 kg", KG) == 45000
    assert parse_qty("0 packs", PACK) == 0
    assert parse_qty("15 dozen", DOZEN) == 180
    assert parse_qty("12", PACK) == 12
    with pytest.raises(ValueError):
        parse_qty("3 dozen", KG)
    assert normalize_phone("+92-300-5550192") == "+923005550192"
    assert normalize_phone("0300 5550192") == "+923005550192"
    assert normalize_phone("923005550192") == "+923005550192"
    with pytest.raises(ValueError):
        normalize_phone("12")


def test_bulk_rules_stored(seeded_db):
    with Session(seeded_db) as s:
        assert s.exec(select(BulkRule)).all()
