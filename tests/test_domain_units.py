"""U3: unit conversion + Roman Urdu normalizer (FR-2.4, FR-6.2). Products here are generic test shapes."""
from dataclasses import dataclass, field

import pytest

from backend.app.domain.normalizer import normalize, phonetic_key
from backend.app.domain.units import (
    QTY_MISSING, QTY_NOT_WHOLE, UNIT_AMBIGUOUS, UNIT_CONFLICT, UNIT_MISSING, convert, line_quantity,
)


@dataclass
class P:
    sale_unit: str
    base_unit: str
    base_per_sale_unit: int
    pack_sizes: dict = field(default_factory=dict)


KG = P("kg", "g", 1000)
DOZEN = P("dozen", "piece", 12)
PACK_1L = P("pack", "pack", 1, {"litre": 1})
SACK = P("kg", "g", 1000, {"bori": 50000})


@pytest.mark.parametrize("phrase, product, expected", [
    ("dedh dozen", DOZEN, 18),
    ("paao", KG, 250),
    ("aadha kilo", KG, 500),
    ("sawa kilo", KG, 1250),
    ("paune do kilo", KG, 1750),
    ("dhai sau gram", KG, 250),
    ("۲ kg", KG, 2000),
    ("2kg", KG, 2000),
    ("do paao", KG, 500),
    ("dedh paao", KG, 375),
    ("saadhe teen kilo", KG, 3500),
    ("pauna kilo", KG, 750),
    ("aadha darjan", DOZEN, 6),
    ("2 darjan", DOZEN, 24),
    ("ڈیڑھ درجن", DOZEN, 18),
    ("1/2 kg", KG, 500),
    ("1.5 kg", KG, 1500),
    ("2 litre", PACK_1L, 2),
    ("3 packet", PACK_1L, 3),
    ("2 bori", SACK, 100000),
])
def test_conversions(phrase, product, expected):
    r = convert(phrase, product)
    assert r.qty_base == expected, r
    assert UNIT_CONFLICT not in r.flags and QTY_NOT_WHOLE not in r.flags


def test_bare_count_for_dozen_product_is_pieces_with_conflict():
    r = convert("2", DOZEN)
    assert r.qty_base == 2 and r.unit_label == "piece"
    assert UNIT_CONFLICT in r.flags
    assert r.alternatives == {"piece": 2, "dozen": 24}


def test_ser_is_always_ambiguous():
    r = convert("ser", KG)
    assert UNIT_AMBIGUOUS in r.flags
    assert UNIT_AMBIGUOUS in convert("do ser", KG).flags


@pytest.mark.parametrize("phrase, product, flag", [
    ("2 kilo", DOZEN, UNIT_CONFLICT),        # kilo of eggs
    ("2 dozen", KG, UNIT_CONFLICT),          # dozen of rice
    ("paao", PACK_1L, UNIT_AMBIGUOUS),       # paao of milk packs
    ("2 packet", KG, UNIT_AMBIGUOUS),        # packet of a kg item without a pack size
    ("2 peti", KG, UNIT_AMBIGUOUS),          # pack word without a size in data
    ("aadha litre", PACK_1L, QTY_NOT_WHOLE),
    ("dedh", DOZEN, QTY_NOT_WHOLE),          # 1.5 eggs
    ("", KG, QTY_MISSING),
])
def test_doubtful_quantities_are_flagged_not_guessed(phrase, product, flag):
    r = convert(phrase, product)
    assert flag in r.flags
    assert r.qty_base is None


def test_bare_number_for_weight_needs_unit():
    r = convert("2", KG)
    assert r.qty_base == 2000 and UNIT_MISSING in r.flags


def test_line_quantity_prefers_verbatim_text():
    assert line_quantity("dedh", "dozen", "dozen", 2.0, DOZEN).qty_base == 18
    assert line_quantity(None, None, "kg", 2.0, KG).qty_base == 2000


def test_normalizer_phonetic_variants():
    assert phonetic_key("cheeni") == phonetic_key("chini") == phonetic_key("cheenee")
    assert phonetic_key("anday") == phonetic_key("ande") == phonetic_key("andey") == phonetic_key("anda")
    assert phonetic_key("chaawal") == phonetic_key("chawal")
    assert phonetic_key("doodh") == phonetic_key("dudh")


def test_normalizer_strips_edge_words_and_script():
    assert normalize("doodh wala") == "doodh"
    assert normalize("Ko chawal bhi") == "chawal"
    assert normalize("دودھ") == "doodh"
    assert normalize("Olper's") == "olpers"
    assert normalize("chaaaaawal!!") == "chaawal"
