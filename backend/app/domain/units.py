"""Quantity phrases -> integer base units (arch §8, FR-2.4, FR-6.2). Code only; word tables in config/units.yaml.

    "dedh dozen" -> 18 piece     "paune do kilo" -> 1750 g     "dhai sau gram" -> 250 g
    bare "2" for a dozen product -> 2 piece + UNIT_CONFLICT (2 pieces or 2 dozen?)
    "ser" -> UNIT_AMBIGUOUS (D-029: always confirmed)

Numbers are Decimal from strings, never floats. Nothing is guessed: a missing or doubtful quantity or unit
comes back with a flag, and the engine asks one question.
"""
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol

from backend.app.config import get_settings, units
from backend.app.domain.normalizer import normalize
from backend.app.importer.schemas import SALE_UNITS

UNIT_CONFLICT = "UNIT_CONFLICT"
UNIT_AMBIGUOUS = "UNIT_AMBIGUOUS"
UNIT_MISSING = "UNIT_MISSING"      # weight/volume product with a bare number: use the last unit or ask
QTY_MISSING = "QTY_MISSING"
QTY_NOT_WHOLE = "QTY_NOT_WHOLE"    # half an egg, half of a 1 L pack


class ProductLike(Protocol):
    sale_unit: str
    base_unit: str
    base_per_sale_unit: int
    pack_sizes: dict | None


@dataclass
class QtyResult:
    qty_base: int | None              # None whenever the engine must ask
    number: Decimal | None            # the quantity as said, e.g. 1.5
    unit_label: str | None            # canonical unit said, e.g. "dozen" for "darjan"
    flags: list[str] = field(default_factory=list)
    alternatives: dict[str, int] = field(default_factory=dict)  # UNIT_CONFLICT readings: label -> qty_base

    @property
    def display_qty(self) -> str:
        return fmt_number(self.number) if self.number is not None else ""


def fmt_number(n: Decimal) -> str:
    s = format(n.normalize(), "f")
    return s.rstrip("0").rstrip(".") if "." in s else s


def _num(tok: str) -> Decimal | None:
    """Digit forms: '2', '1.5', '1/2', '½', '2½'."""
    tok = "0.5" + tok[1:] if tok.startswith("½") else tok.replace("½", ".5")
    try:
        if "/" in tok:
            a, b = tok.split("/", 1)
            return Decimal(a) / Decimal(b)
        return Decimal(tok)
    except (InvalidOperation, ZeroDivisionError, ValueError):
        return None


def _tokens(phrase: str) -> list[str]:
    text = re.sub(r"(\d)([^\d\s./½])", r"\1 \2", normalize(phrase))  # "2kg" -> "2 kg"
    return text.split()


def _unit_amount(word: str, product: ProductLike) -> tuple[Decimal | None, list[str]]:
    """Base units in one `word` for this product, or flags explaining why not."""
    pack_sizes = product.pack_sizes or {}
    if word in pack_sizes:  # data-defined, e.g. bori=50kg, litre=1 (pack)
        return Decimal(pack_sizes[word]), []
    spec = (units().get("units") or {}).get(word)
    if spec is None:
        return None, [UNIT_AMBIGUOUS]  # pack word with no size in the data
    raw = spec["amount"]
    flags: list[str] = []
    if raw in ("ser_grams", "40_ser"):  # D-029: ser is never assumed
        amount = get_settings().ser_grams * (40 if raw == "40_ser" else 1)
        flags.append(UNIT_AMBIGUOUS)
    else:
        amount = raw
    if spec.get("always_ambiguous") and UNIT_AMBIGUOUS not in flags:
        flags.append(UNIT_AMBIGUOUS)
    if spec["base"] != product.base_unit:
        if product.base_unit in (spec.get("ambiguous_for") or []) or spec["base"] == "pack":
            return None, [UNIT_AMBIGUOUS]  # "paao doodh", "packet chawal" without a size
        return None, [UNIT_CONFLICT]  # "2 kilo anday", "2 dozen chawal"
    return Decimal(amount), flags


def _is_unit(word: str, product: ProductLike) -> bool:
    table = units()
    return (word in (product.pack_sizes or {}) or word in (table.get("units") or {})
            or word in (table.get("pack_words") or []))


def _label(word: str) -> str:
    spec = (units().get("units") or {}).get(word)
    if spec and isinstance(spec.get("amount"), int):
        return SALE_UNITS.get((spec["base"], spec["amount"]), word)
    return word


def read_number(tokens: list[str], product: ProductLike) -> tuple[Decimal | None, str | None]:
    """Walk tokens (number words, digits, fractions, multipliers) up to the first unit word.

    Returns (number or None, unit word or None). Other words are item text and are skipped.
    """
    table = units()
    words: dict[str, Any] = table.get("number_words") or {}
    fractions: dict[str, Any] = table.get("fractions") or {}
    multipliers: dict[str, Any] = table.get("multipliers") or {}
    value: Decimal | None = None
    pending: dict | None = None  # sawa / paune / saadhe waiting for the number they modify
    for tok in tokens:
        n = _num(tok) if tok[0].isdigit() or tok[0] == "½" else None
        if n is None and tok in words:
            n = Decimal(words[tok])
        if n is not None:
            if pending and n >= Decimal(pending.get("min_n", 0)):
                n += Decimal(pending["with_n"])
            pending = None
            value = n
        elif tok in multipliers:
            if pending and "alone" in pending:
                value = Decimal(pending["alone"])
            pending = None
            value = (value if value is not None else Decimal(1)) * multipliers[tok]
        elif tok in fractions:
            spec = fractions[tok]
            if "with_n" in spec:
                pending = spec
            else:
                value = Decimal(spec["alone"])
        elif _is_unit(tok, product):
            if pending and "alone" in pending:
                value = Decimal(pending["alone"])
            return value, tok
    if pending and "alone" in pending:
        value = Decimal(pending["alone"])
    return value, None


def convert(phrase: str, product: ProductLike) -> QtyResult:
    """'dedh dozen' / 'paao' / '2' -> QtyResult in the product's base unit."""
    number, unit_word = read_number(_tokens(phrase), product)
    if unit_word is None:
        if number is None:
            return QtyResult(None, None, None, [QTY_MISSING])
        return _bare_number(number, product)
    if number is None:
        number = Decimal(1)  # "paao cheeni", "kilo chawal"
    amount, flags = _unit_amount(unit_word, product)
    label = _label(unit_word)
    if amount is None:
        return QtyResult(None, number, label, flags)
    return _whole(number * amount, number, label, flags)


def _bare_number(number: Decimal, product: ProductLike) -> QtyResult:
    per = product.base_per_sale_unit
    if product.base_unit == "piece" and per > 1:
        # FR-6.2: "2 anday" = 2 pieces, but may mean 2 dozen -> one question with both prices.
        res = _whole(number, number, "piece", [UNIT_CONFLICT])
        if res.qty_base is not None:
            res.alternatives["piece"] = res.qty_base
        if (number * per) == (number * per).to_integral_value():
            res.alternatives[product.sale_unit] = int(number * per)
        return res
    flags = [UNIT_MISSING] if product.base_unit in ("g", "ml") else []
    return _whole(number * per, number, product.sale_unit, flags)


def _whole(base: Decimal, number: Decimal, label: str, flags: list[str]) -> QtyResult:
    if base != base.to_integral_value():
        return QtyResult(None, number, label, [*flags, QTY_NOT_WHOLE])
    return QtyResult(int(base), number, label, flags)


def line_quantity(quantity_text: str | None, unit_text: str | None, unit: str | None,
                  quantity: float | None, product: ProductLike) -> QtyResult:
    """Quantity for one extracted Line. Code recomputes from the verbatim text; the LLM's numeric reading
    and unit label are fallbacks only (arch §4)."""
    qty_part = quantity_text or ("" if quantity is None else fmt_number(Decimal(str(quantity))))
    unit_part = unit_text or ("" if unit in (None, "unknown") else unit)
    return convert(f"{qty_part} {unit_part}", product)
