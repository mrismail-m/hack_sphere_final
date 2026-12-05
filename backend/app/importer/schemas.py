"""Row schemas and value parsers for imported files (arch §17.2).

Every value arrives as a string (pandas dtype=str). Money is parsed with Decimal into integer paisa (D-003);
quantities into integer base units using the unit words in config/units.yaml.
"""
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from pydantic import BaseModel, field_validator

from backend.app.config import units

# Sale unit name for each (base unit, base amount) pair.
SALE_UNITS = {("g", 1000): "kg", ("g", 1): "g", ("ml", 1000): "litre", ("ml", 1): "ml",
              ("pack", 1): "pack", ("piece", 12): "dozen", ("piece", 1): "piece"}
ALLOWED_UNITS = {"kg": ["kg", "g"], "g": ["g", "kg"], "litre": ["litre", "ml"], "ml": ["ml", "litre"],
                 "pack": ["pack"], "dozen": ["dozen", "piece"], "piece": ["piece"]}

_NUM = r"\d[\d,]*(?:\.\d+)?"


@dataclass(frozen=True)
class UnitDef:
    base: str
    amount: int


def unit_def(word: str) -> UnitDef | None:
    """Unit word -> base unit + amount, from config/units.yaml. Only fixed-size units qualify."""
    spec = (units().get("units") or {}).get(word.strip().lower().rstrip("."))
    if not spec or not isinstance(spec.get("amount"), int):
        return None
    return UnitDef(spec["base"], spec["amount"])


def to_decimal(text: str) -> Decimal:
    cleaned = re.sub(r"(?i)^\s*rs\.?\s*", "", text.strip()).replace(",", "")
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        raise ValueError(f"not a number: {text!r}") from None
    if value < 0:
        raise ValueError(f"negative: {text!r}")
    return value


def rs_to_paisa(text: str) -> int:
    return int((to_decimal(text) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def qty_to_base(qty: Decimal, unit_word: str | None, sale: UnitDef) -> int:
    """`qty unit_word` in the product's base unit. No unit word = sale units."""
    u = unit_def(unit_word) if unit_word else sale
    if u is None:
        raise ValueError(f"unknown unit {unit_word!r}")
    if u.base != sale.base:
        raise ValueError(f"unit {unit_word!r} does not fit a {sale.base} product")
    base = qty * u.amount
    if base != base.to_integral_value():
        raise ValueError(f"{qty} {unit_word} is not a whole number of {sale.base}")
    return int(base)


def parse_qty(text: str, sale: UnitDef) -> int:
    """'45 kg' / '0 packs' / '15 dozen' / '12' -> base units."""
    m = re.fullmatch(rf"\s*({_NUM})\s*([^\d\s][\w.]*)?\s*", text)
    if not m:
        raise ValueError(f"cannot read quantity {text!r}")
    return qty_to_base(to_decimal(m.group(1)), m.group(2), sale)


def parse_bulk_rule(text: str, sale: UnitDef) -> tuple[list[tuple[int, int]], int | None]:
    """'10+ kg: Rs 300/kg' -> ([(min_qty_base, unit_price_paisa per sale unit)], piece_price_paisa).

    'None (Rs 30/egg)' -> no tiers, piece price Rs 30. Several tiers may be separated by ';'.
    """
    text = text.strip()
    if not text:
        return [], None
    tiers: list[tuple[int, int]] = []
    piece_price = None
    if re.match(r"(?i)^(none|no|nil|-|n/?a)\b", text):
        m = re.search(rf"(?i)rs\.?\s*({_NUM})\s*/\s*(\w+)", text)
        if m:
            per = unit_def(m.group(2))
            if per is None or per.base != sale.base or per.amount != 1:
                raise ValueError(f"cannot read piece price in {text!r}")
            piece_price = rs_to_paisa(m.group(1))
        return tiers, piece_price
    for part in filter(None, (p.strip() for p in text.split(";"))):
        m = re.fullmatch(rf"(?i)({_NUM})\s*\+?\s*([a-z]+)?\s*[:=\-]?\s*(?:rs\.?)?\s*({_NUM})\s*(?:/\s*([a-z]+))?\.?", part)
        if not m:
            raise ValueError(f"cannot read bulk rule {part!r}")
        min_base = qty_to_base(to_decimal(m.group(1)), m.group(2), sale)
        price = rs_to_paisa(m.group(3))
        if m.group(4):  # price quoted per another unit, e.g. per gram -> convert to per sale unit
            per = unit_def(m.group(4))
            if per is None or per.base != sale.base:
                raise ValueError(f"cannot read price unit in {part!r}")
            price = int((Decimal(price) * sale.amount / per.amount).quantize(Decimal(1), rounding=ROUND_HALF_UP))
        tiers.append((min_base, price))
    return tiers, piece_price


def parse_pack_sizes(text: str, sale: UnitDef) -> dict[str, int]:
    """'bori=50kg; peti=12' -> {'bori': 50000, 'peti': 12} in base units."""
    out: dict[str, int] = {}
    for part in filter(None, (p.strip() for p in re.split(r"[;,|]", text))):
        name, sep, qty = part.partition("=")
        if not sep:
            raise ValueError(f"pack size needs name=qty: {part!r}")
        out[name.strip().lower()] = parse_qty(qty, sale)
    return out


def split_aliases(text: str) -> list[str]:
    seen: list[str] = []
    for a in re.split(r"[,;/|]", text):
        a = a.strip().lower()
        if a and a not in seen:
            seen.append(a)
    return seen


def normalize_phone(text: str) -> str:
    """Any Pakistani/international format -> E.164, e.g. '+92-321-1234567' / '0321 1234567' -> '+923211234567'."""
    raw = text.strip()
    digits = re.sub(r"\D", "", raw)
    if raw.startswith("+"):
        e164 = "+" + digits
    elif digits.startswith("00"):
        e164 = "+" + digits[2:]
    elif digits.startswith("0") and len(digits) == 11:
        e164 = "+92" + digits[1:]
    elif digits.startswith("92") and len(digits) == 12:
        e164 = "+" + digits
    elif len(digits) == 10 and digits.startswith("3"):
        e164 = "+92" + digits
    else:
        raise ValueError(f"cannot read phone {text!r}")
    if not 11 <= len(e164) <= 16:
        raise ValueError(f"cannot read phone {text!r}")
    return e164


def mask_phone(e164: str) -> str:
    """'+923211234567' -> '+92-321-***-4567' (agents.md §5.7)."""
    if e164.startswith("+92") and len(e164) == 13:
        return f"+92-{e164[3:6]}-***-{e164[-4:]}"
    return e164[:4] + "***" + e164[-4:]


def _required(v: str, name: str) -> str:
    if not v or not v.strip():
        raise ValueError(f"{name} is required")
    return v.strip()


class ProductIn(BaseModel):
    sku: str
    item_name: str
    name_ur: str = ""
    aliases: str = ""
    unit: str
    price: str
    bulk_rule: str = ""
    bulk_min_qty: str = ""
    bulk_price: str = ""
    piece_price: str = ""
    stock: str = ""
    category: str = ""
    reorder_level: str = ""
    pack_sizes: str = ""

    @field_validator("sku", "item_name", "unit", "price")
    @classmethod
    def _req(cls, v: str, info) -> str:
        return _required(v, info.field_name)

    def parsed(self) -> dict:
        sale = unit_def(self.unit)
        if sale is None or (sale.base, sale.amount) not in SALE_UNITS:
            raise ValueError(f"unknown unit {self.unit!r}")
        sale_unit = SALE_UNITS[(sale.base, sale.amount)]
        tiers, piece_price = parse_bulk_rule(self.bulk_rule, sale)
        if self.bulk_min_qty.strip() and self.bulk_price.strip():
            tiers.append((parse_qty(self.bulk_min_qty, sale), rs_to_paisa(self.bulk_price)))
        if self.piece_price.strip():
            piece_price = rs_to_paisa(re.sub(r"/.*$", "", self.piece_price))
        return {
            "sku": self.sku.upper(),
            "name_en": self.item_name.strip(),
            "name_ur": self.name_ur.strip() or None,
            "aliases": split_aliases(self.aliases),
            "category": self.category.strip().lower() or None,
            "sale_unit": sale_unit,
            "base_unit": sale.base,
            "base_per_sale_unit": sale.amount,
            "allowed_units": ALLOWED_UNITS[sale_unit],
            "price_paisa": rs_to_paisa(self.price),
            "tiers": sorted(tiers),
            "piece_price_paisa": piece_price,
            "stock_base": parse_qty(self.stock, sale) if self.stock.strip() else None,
            "reorder_level_base": parse_qty(self.reorder_level, sale) if self.reorder_level.strip() else 0,
            "pack_sizes": parse_pack_sizes(self.pack_sizes, sale) if self.pack_sizes.strip() else {},
        }


class StockIn(BaseModel):
    sku: str
    stock: str

    @field_validator("sku", "stock")
    @classmethod
    def _req(cls, v: str, info) -> str:
        return _required(v, info.field_name)


class PriceUpdateIn(BaseModel):
    sku: str
    price: str
    bulk_rule: str = ""
    effective_from: str = ""

    @field_validator("sku", "price")
    @classmethod
    def _req(cls, v: str, info) -> str:
        return _required(v, info.field_name)

    def effective(self) -> datetime | None:
        return datetime.fromisoformat(self.effective_from.strip()) if self.effective_from.strip() else None


class CustomerIn(BaseModel):
    name: str = ""
    phone: str
    type: str = "household"
    credit_limit: str = "0"
    balance: str = "0"
    default_payment: str = ""

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str) -> str:
        return normalize_phone(_required(v, "phone"))

    @field_validator("type")
    @classmethod
    def _type(cls, v: str) -> str:
        v = (v or "household").strip().lower()
        if v not in ("household", "wholesale"):
            raise ValueError(f"type must be household or wholesale, got {v!r}")
        return v

    @field_validator("default_payment")
    @classmethod
    def _payment(cls, v: str) -> str:
        v = v.strip().lower()
        if v and v not in ("credit", "cash"):
            raise ValueError(f"default_payment must be credit or cash, got {v!r}")
        return v


class OrderHistoryIn(BaseModel):
    phone: str
    date: str = ""
    days_ago: str = ""
    sku: str
    qty: str
    unit: str = ""

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str) -> str:
        return normalize_phone(_required(v, "phone"))

    @field_validator("sku", "qty")
    @classmethod
    def _req(cls, v: str, info) -> str:
        return _required(v, info.field_name)

    def order_date(self, today: date) -> date:
        if self.date.strip():
            return date.fromisoformat(self.date.strip())
        if self.days_ago.strip():
            return today - timedelta(days=int(self.days_ago))
        raise ValueError("date or days_ago is required")
