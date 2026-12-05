"""U4: matching + memory against the seed files (FR-2.2, FR-3.x)."""
import csv
from pathlib import Path

from sqlmodel import Session, select

from backend.app.domain import engine
from backend.app.domain.matching import ASK, AUTO, DID_YOU_MEAN, SILENT, UNKNOWN, UNKNOWN_ITEM, match_item
from backend.app.domain.memory import repeat_last, repeat_usual
from backend.app.models import Alias, Customer, Price, Product

SEED = Path(__file__).resolve().parents[1] / "seed"
NEW_CUSTOMER = "C-newnumber"


def _tariq(s: Session) -> str:
    return s.exec(select(Customer)).one().id


def _history() -> list[dict]:
    with (SEED / "order_history.csv").open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def test_seeded_customer_gets_history_item_without_question(seeded_db):
    with Session(seeded_db) as s:
        r = match_item(s, "chawal", _tariq(s))
        assert r.decision == AUTO and r.sku == "RICE-01" and not r.needs_question


def test_new_customer_is_asked_with_both_prices(seeded_db):
    with Session(seeded_db) as s:
        r = match_item(s, "chawal", NEW_CUSTOMER)
        assert r.decision == ASK
        assert {c.sku for c in r.candidates} == {"RICE-01", "RICE-02"}
        assert all(c.price_paisa for c in r.candidates)
        assert len({c.price_paisa for c in r.candidates}) == 2


def test_history_reference_resolves_to_last_bought_variant_and_qty(seeded_db):
    milk = next(h for h in _history() if h["sku"].startswith("MILK"))
    with Session(seeded_db) as s:
        r = match_item(s, "doodh", _tariq(s), is_history_ref=True)
        assert r.decision == AUTO and r.method == "history"
        assert r.sku == milk["sku"]
        assert r.history_line.qty_base == int(milk["qty"]) and r.history_line.display_unit == milk["unit"]


def test_unknown_item_offers_catalog_options(seeded_db):
    with Session(seeded_db) as s:
        r = match_item(s, "sabun", _tariq(s))
        assert r.decision == UNKNOWN and UNKNOWN_ITEM in r.flags and r.candidates


def test_unknown_variant_of_known_group_offers_the_group(seeded_db):
    with Session(seeded_db) as s:
        r = match_item(s, "broken chawal", NEW_CUSTOMER)
        assert r.decision == UNKNOWN and UNKNOWN_ITEM in r.flags
        assert {c.sku for c in r.candidates} == {"RICE-01", "RICE-02"}


def test_specific_alias_and_brand_auto_select(seeded_db):
    with Session(seeded_db) as s:
        assert match_item(s, "basmati chawal", NEW_CUSTOMER).sku == "RICE-01"
        r = match_item(s, "doodh", NEW_CUSTOMER, brand="Tarang")
        assert r.decision == AUTO and r.sku == "MILK-02"


def test_typo_gives_one_did_you_mean(seeded_db):
    with Session(seeded_db) as s:
        r = match_item(s, "cheenii", NEW_CUSTOMER)  # phonetic key still matches "cheeni" -> exact
        assert r.sku == "SUG-01"
        r = match_item(s, "shugar", NEW_CUSTOMER)
        assert r.decision == DID_YOU_MEAN and r.sku == "SUG-01"


def test_same_price_candidates_are_picked_silently(seeded_db):
    with Session(seeded_db) as s:
        rice2 = s.exec(select(Price).where(Price.sku == "RICE-02")).one()
        rice1 = s.exec(select(Price).where(Price.sku == "RICE-01")).one()
        rice2.price_paisa = rice1.price_paisa
        s.add(rice2)
        s.commit()
        assert match_item(s, "chawal", NEW_CUSTOMER).decision == SILENT


def test_owner_correction_wins(seeded_db):
    """Owner corrects this customer's "chawal" to the other rice: beats their own history (arch §7.6)."""
    with Session(seeded_db) as s:
        tariq = _tariq(s)
        s.add(Alias(alias_norm="chawal", phonetic_key="chaval", sku="RICE-02", customer_id=tariq,
                    source="owner", weight=1))
        s.add(Alias(alias_norm="chawal", phonetic_key="chaval", sku="RICE-01", customer_id=tariq,
                    source="owner", weight=-1))
        s.commit()
        r = match_item(s, "chawal", tariq)
        assert r.decision == AUTO and r.sku == "RICE-02" and r.method == "owner_alias"
        assert match_item(s, "chawal", NEW_CUSTOMER).decision == ASK  # other customers unaffected


def test_repeat_last_and_usual(seeded_db):
    with Session(seeded_db) as s:
        last = repeat_last(s, _tariq(s))
        assert {ln.sku for ln in last} == {h["sku"] for h in _history()}
        assert {ln.sku for ln in repeat_usual(s, _tariq(s))} == {h["sku"] for h in _history()}
        assert repeat_last(s, NEW_CUSTOMER) == []


def test_candidate_names_are_names_only(seeded_db):
    with Session(seeded_db) as s:
        tariq = _tariq(s)
        products = s.exec(select(Product)).all()
        prices = [str(p.price_paisa // 100) for p in s.exec(select(Price)).all()]
    names = engine.candidate_names("2 kilo chawal aur doodh", tariq)
    assert names and set(names) <= {p.name_en for p in products}
    assert not any(price in name for name in names for price in prices if len(price) > 2)
    vocab = engine.vocabulary_terms()
    assert "chawal" in vocab and "dedh" in vocab
