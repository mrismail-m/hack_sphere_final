"""Data import: CSV/XLSX/JSON -> validate rows -> apply all good rows in one transaction (arch §17.2).

Nothing about the shop is hardcoded: catalog, prices, stock, customers and history all come from files.
Contract (agents.md §4.8): import_dir(path), import_file(kind, path), reset_demo().
"""
import hashlib
import json
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import pandas as pd
from pydantic import ValidationError
from sqlmodel import Session, SQLModel, delete, select

from backend.app.config import get_settings
from backend.app.db import get_engine, immediate_session, init_db
from backend.app.domain.engine import customer_pid
from backend.app.domain.ids import next_order_id
from backend.app.domain.ledger import balance_paisa
from backend.app.domain.normalizer import normalize, phonetic_key
from backend.app.domain.stock import available_base
from backend.app.importer.schemas import (
    CustomerIn, OrderHistoryIn, PriceUpdateIn, ProductIn, StockIn, UnitDef, mask_phone, normalize_phone, parse_bulk_rule,
    parse_qty, qty_to_base, rs_to_paisa, to_decimal,
)
from backend.app.models import (
    Alias, BulkRule, ConversationState, Correction, Customer, Decision, ImportRun, LedgerEntry, Message, Order,
    OrderLine, OrderVersion, PendingQuestion, Price, ProcessedMessage, Product, StockMove,
)
from backend.app.models.common import utcnow

log = logging.getLogger(__name__)

# Applied in this order so history can reference products and customers.
KINDS = ("products", "stock", "prices", "customers", "order_history")
EXTENSIONS = (".csv", ".xlsx", ".xls", ".json")

SYNONYMS: dict[str, dict[str, str]] = {
    "products": {"name": "item_name", "product": "item_name", "product_name": "item_name", "item": "item_name",
                 "alias": "aliases", "other_names": "aliases", "rate": "price", "price_rs": "price",
                 "qty": "stock", "quantity": "stock", "stock_qty": "stock", "uom": "unit", "sale_unit": "unit",
                 "urdu_name": "name_ur", "bulk": "bulk_rule", "bulk_discount": "bulk_rule"},
    "stock": {"qty": "stock", "quantity": "stock"},
    "prices": {"rate": "price", "bulk": "bulk_rule", "bulk_discount": "bulk_rule", "date": "effective_from"},
    "customers": {"customer_name": "name", "mobile": "phone", "phone_number": "phone", "number": "phone",
                  "customer_type": "type", "limit": "credit_limit", "current_balance": "balance",
                  "opening_balance": "balance", "payment": "default_payment"},
    "order_history": {"mobile": "phone", "phone_number": "phone", "quantity": "qty", "uom": "unit",
                      "order_date": "date"},
}


@dataclass
class ImportReport:
    kind: str
    filename: str
    rows_ok: int = 0
    rows_err: int = 0
    errors: list[dict[str, Any]] = field(default_factory=list)

    def error(self, row: int, message: str) -> None:
        self.rows_err += 1
        self.errors.append({"row": row, "error": message})

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "filename": self.filename, "rows_ok": self.rows_ok,
                "rows_err": self.rows_err, "errors": self.errors}


# ---------- reading ----------

def _norm_header(h: str) -> str:
    return str(h).strip().lower().replace(" ", "_").replace("-", "_")


def read_rows(kind: str, path: Path) -> list[tuple[int, dict[str, str]]]:
    """(file line number, row) pairs with normalized headers and string values."""
    ext = path.suffix.lower()
    if ext == ".csv":
        df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    elif ext in (".xlsx", ".xls"):
        df = pd.read_excel(path, dtype=str).fillna("")
    elif ext == ".json":
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        df = pd.DataFrame(data if isinstance(data, list) else data.get(kind, [])).fillna("").astype(str)
    else:
        raise ValueError(f"unsupported file type {ext}")
    synonyms = SYNONYMS[kind]
    cols = [synonyms.get(_norm_header(c), _norm_header(c)) for c in df.columns]
    rows = []
    for i, values in enumerate(df.itertuples(index=False), start=2):  # line 1 is the header
        row = {c: str(v).strip() for c, v in zip(cols, values)}
        if any(row.values()):
            rows.append((i, row))
    return rows


def find_file(directory: Path, kind: str) -> Path | None:
    for ext in EXTENSIONS:
        p = directory / f"{kind}{ext}"
        if p.is_file():
            return p
    return None


# ---------- public contract ----------

def import_file(kind: str, path: Path) -> ImportReport:
    if kind not in KINDS:
        raise ValueError(f"unknown import kind {kind!r}; expected one of {KINDS}")
    path = Path(path)
    report = ImportReport(kind, path.name)
    try:
        rows = read_rows(kind, path)
    except Exception as e:  # unreadable file: report it, never crash the caller
        report.error(0, f"cannot read file: {e}")
        rows = []
    sha = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ""
    with immediate_session() as s:
        if rows:
            APPLY[kind](s, rows, report)
        s.add(ImportRun(kind=kind, filename=path.name, sha256=sha, rows_ok=report.rows_ok,
                        rows_err=report.rows_err, errors_json=report.errors))
    log.info("import %s %s: %d ok, %d errors", kind, path.name, report.rows_ok, report.rows_err)
    return report


def import_dir(path: Path) -> list[ImportReport]:
    path = Path(path)
    return [import_file(kind, f) for kind in KINDS if (f := find_file(path, kind))]


def seed(force: bool = False) -> list[ImportReport]:
    """Load seed files, only when the catalog is empty (README §5.4)."""
    init_db()
    with Session(get_engine()) as s:
        if not force and s.exec(select(Product).limit(1)).first():
            return []
    return import_dir(get_settings().path(get_settings().seed_dir))


def reset_demo() -> list[ImportReport]:
    """Wipe every table and reload the seed files."""
    engine = get_engine()
    import backend.app.models  # noqa: F401

    SQLModel.metadata.drop_all(engine)
    init_db()
    return import_dir(get_settings().path(get_settings().seed_dir))


def reset_customer(phone: str, directory: Path | None = None) -> list[ImportReport]:
    """Remove one customer's runtime data (orders, ledger, chat, questions), then reload their rows from
    the seed files so they start again exactly as imported. A number not in the files becomes new again.
    """
    e164 = normalize_phone(phone)
    pid = customer_pid(e164)
    with immediate_session() as s:
        order_ids = s.exec(select(Order.id).where(Order.customer_id == pid)).all()
        decision_ids = s.exec(select(Decision.id).where(
            (Decision.customer_id == pid) | (Decision.order_id.in_(order_ids)))).all()
        s.exec(delete(Correction).where((Correction.customer_id == pid) | (Correction.decision_id.in_(decision_ids))))
        s.exec(delete(Decision).where(Decision.id.in_(decision_ids)))
        s.exec(delete(PendingQuestion).where(PendingQuestion.customer_id == pid))
        s.exec(delete(StockMove).where(StockMove.order_id.in_(order_ids)))  # restores stock
        s.exec(delete(OrderLine).where(OrderLine.order_id.in_(order_ids)))
        s.exec(delete(OrderVersion).where(OrderVersion.order_id.in_(order_ids)))
        s.exec(delete(Order).where(Order.id.in_(order_ids)))
        s.exec(delete(LedgerEntry).where(LedgerEntry.customer_id == pid))
        s.exec(delete(Alias).where(Alias.customer_id == pid))
        s.exec(delete(ConversationState).where(ConversationState.customer_id == pid))
        s.exec(delete(Message).where(Message.customer_id == pid))
        s.exec(delete(ProcessedMessage).where(ProcessedMessage.customer_id == pid))
        s.exec(delete(Customer).where(Customer.id == pid))

    directory = Path(directory) if directory else get_settings().path(get_settings().seed_dir)
    reports = []
    for kind in ("customers", "order_history"):
        f = find_file(directory, kind)
        if not f:
            continue
        rows = []
        for line, row in read_rows(kind, f):
            try:
                if normalize_phone(row.get("phone", "")) == e164:
                    rows.append((line, row))
            except ValueError:
                continue
        report = ImportReport(kind, f.name)
        if rows:
            with immediate_session() as s:
                APPLY[kind](s, rows, report)
        reports.append(report)
    return reports


# ---------- appliers (run inside one transaction) ----------

def _validate(model, line: int, row: dict, report: ImportReport):
    try:
        return model.model_validate(row)
    except ValidationError as e:
        report.error(line, "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors()))
        return None


def _sale_unit(p: Product) -> UnitDef:
    return UnitDef(p.base_unit, p.base_per_sale_unit)


def _current_price(s: Session, sku: str) -> int | None:
    row = s.exec(select(Price).where(Price.sku == sku, Price.effective_from <= utcnow())
                 .order_by(Price.effective_from.desc(), Price.id.desc())).first()
    return row.price_paisa if row else None


def _set_stock(s: Session, sku: str, target: int, actor: str) -> None:
    has_moves = s.exec(select(StockMove.id).where(StockMove.sku == sku).limit(1)).first() is not None
    delta = target - available_base(s, sku)
    if delta or not has_moves:
        s.add(StockMove(sku=sku, delta_base=delta, reason="import_set" if has_moves else "opening", actor=actor))


def _replace_bulk(s: Session, sku: str, tiers: list[tuple[int, int]], when: datetime | None = None) -> None:
    s.exec(delete(BulkRule).where(BulkRule.sku == sku))
    for min_base, price in tiers:
        s.add(BulkRule(sku=sku, min_qty_base=min_base, unit_price_paisa=price, effective_from=when or utcnow()))


def _group_keys(parsed: list[dict]) -> dict[str, str | None]:
    """group_key = category column, else the first generic alias shared with another product
    (both rice SKUs share 'chawal'), else none."""
    counts: dict[str, int] = defaultdict(int)
    for p in parsed:
        for a in p["aliases"]:
            counts[a] += 1
    return {p["sku"]: p["category"] or next((a for a in p["aliases"] if counts[a] > 1), None) for p in parsed}


def rebuild_catalog_aliases(s: Session) -> None:
    """Catalog aliases -> `aliases` rows (normalized + phonetic key). Owner/auto aliases are kept."""
    s.exec(delete(Alias).where(Alias.source == "catalog"))
    for p in s.exec(select(Product).where(Product.active == True)).all():  # noqa: E712
        names = [p.name_en, *(p.aliases or [])] + ([p.name_ur] if p.name_ur else [])
        for name in dict.fromkeys(n for n in map(normalize, names) if n):
            s.add(Alias(alias_norm=name, phonetic_key=phonetic_key(name), sku=p.sku, source="catalog"))


def apply_products(s: Session, rows, report: ImportReport) -> None:
    parsed: list[dict] = []
    seen: set[str] = set()
    for line, row in rows:
        item = _validate(ProductIn, line, row, report)
        if item is None:
            continue
        try:
            p = item.parsed()
        except ValueError as e:
            report.error(line, str(e))
            continue
        if p["sku"] in seen:
            report.error(line, f"duplicate sku {p['sku']}")
            continue
        seen.add(p["sku"])
        parsed.append(p)
    if not parsed:
        return
    groups = _group_keys(parsed)
    for p in parsed:
        product = s.get(Product, p["sku"]) or Product(sku=p["sku"], name_en="", sale_unit="", base_unit="",
                                                       base_per_sale_unit=1)
        for k in ("name_en", "name_ur", "sale_unit", "base_unit", "base_per_sale_unit", "allowed_units",
                  "aliases", "piece_price_paisa", "reorder_level_base", "pack_sizes"):
            setattr(product, k, p[k])
        product.group_key = groups[p["sku"]]
        product.active = True
        s.add(product)
        s.flush()
        if _current_price(s, p["sku"]) != p["price_paisa"]:
            s.add(Price(sku=p["sku"], price_paisa=p["price_paisa"], source="daily_file"))
        _replace_bulk(s, p["sku"], p["tiers"])
        if p["stock_base"] is not None:
            _set_stock(s, p["sku"], p["stock_base"], actor="import")
        report.rows_ok += 1
    # A catalog file is the full catalog: products missing from it stop being sold.
    for old in s.exec(select(Product).where(Product.sku.not_in(seen))).all():
        old.active = False
        s.add(old)
    rebuild_catalog_aliases(s)


def apply_stock(s: Session, rows, report: ImportReport) -> None:
    for line, row in rows:
        item = _validate(StockIn, line, row, report)
        if item is None:
            continue
        product = s.get(Product, item.sku.upper())
        if product is None:
            report.error(line, f"unknown sku {item.sku}")
            continue
        try:
            _set_stock(s, product.sku, parse_qty(item.stock, _sale_unit(product)), actor="import")
        except ValueError as e:
            report.error(line, str(e))
            continue
        report.rows_ok += 1


def apply_prices(s: Session, rows, report: ImportReport) -> None:
    for line, row in rows:
        item = _validate(PriceUpdateIn, line, row, report)
        if item is None:
            continue
        product = s.get(Product, item.sku.upper())
        if product is None:
            report.error(line, f"unknown sku {item.sku}")
            continue
        try:
            when = item.effective() or utcnow()
            price = rs_to_paisa(item.price)
            tiers, piece_price = parse_bulk_rule(item.bulk_rule, _sale_unit(product))
        except ValueError as e:
            report.error(line, str(e))
            continue
        s.add(Price(sku=product.sku, price_paisa=price, effective_from=when, source="daily_file"))
        if item.bulk_rule.strip():
            _replace_bulk(s, product.sku, tiers, when)
            if piece_price is not None:
                product.piece_price_paisa = piece_price
                s.add(product)
        report.rows_ok += 1


def apply_customers(s: Session, rows, report: ImportReport) -> None:
    for line, row in rows:
        item = _validate(CustomerIn, line, row, report)
        if item is None:
            continue
        try:
            limit = rs_to_paisa(item.credit_limit or "0")
            balance = rs_to_paisa(item.balance or "0")
        except ValueError as e:
            report.error(line, str(e))
            continue
        pid = customer_pid(item.phone)
        customer = s.get(Customer, pid)
        is_new = customer is None
        if is_new:
            customer = Customer(id=pid, phone_e164=item.phone, phone_masked=mask_phone(item.phone),
                                opening_balance_paisa=balance)
        customer.name = item.name or customer.name
        customer.customer_type = item.type
        customer.credit_limit_paisa = limit
        if item.default_payment:
            customer.default_payment = item.default_payment
        s.add(customer)
        s.flush()
        # Balance lives in the ledger: new customers get an opening entry, existing ones an adjustment.
        delta = balance - (0 if is_new else balance_paisa(s, pid))
        if delta:
            s.add(LedgerEntry(txn_id=f"IMP-{pid}-{utcnow():%Y%m%d%H%M%S%f}", customer_id=pid, account="AR",
                              direction="debit" if delta > 0 else "credit", amount_paisa=abs(delta),
                              kind="opening" if is_new else "owner_adjust", actor="import"))
        report.rows_ok += 1


def _line_total(qty_base: int, unit_price_paisa: int, base_per_sale_unit: int) -> int:
    """Half-up per line to whole rupees (D-028)."""
    step = get_settings().round_line_to
    raw = Decimal(qty_base) * unit_price_paisa / base_per_sale_unit
    return int((raw / step).quantize(Decimal(1), rounding=ROUND_HALF_UP) * step)


def apply_order_history(s: Session, rows, report: ImportReport) -> None:
    """Past orders become delivered v1 orders, so "same as last time" works. Priced at today's base price
    (the files carry no historical prices). Re-importing the same file does not duplicate orders."""
    today = datetime.now(timezone.utc).date()
    baskets: dict[tuple[str, date], list[tuple[int, Product, OrderHistoryIn, int]]] = defaultdict(list)
    for line, row in rows:
        item = _validate(OrderHistoryIn, line, row, report)
        if item is None:
            continue
        try:
            day = item.order_date(today)
            product = s.get(Product, item.sku.upper())
            if product is None:
                raise ValueError(f"unknown sku {item.sku}")
            if s.get(Customer, customer_pid(item.phone)) is None:
                raise ValueError("phone not found in customers")
            qty_base = qty_to_base(to_decimal(item.qty), item.unit or None, _sale_unit(product))
        except ValueError as e:
            report.error(line, str(e))
            continue
        baskets[(customer_pid(item.phone), day)].append((line, product, item, qty_base))

    for (pid, day), lines in baskets.items():
        content_hash = hashlib.sha256(
            "|".join(sorted(f"{p.sku}:{q}" for _, p, _, q in lines)).encode()).hexdigest()
        exists = s.exec(select(Order.id).where(Order.customer_id == pid, Order.channel == "import",
                                               Order.content_hash == content_hash)).first()
        if exists:
            report.rows_ok += len(lines)
            continue
        when = datetime.combine(day, time(12, 0), tzinfo=timezone.utc)
        order = Order(id=next_order_id(s), customer_id=pid, status="delivered", current_version=1,
                      channel="import", source_msg_id="import", content_hash=content_hash,
                      created_at=when, updated_at=when)
        s.add(order)
        s.flush()
        total = 0
        for n, (_, product, item, qty_base) in enumerate(lines, start=1):
            price = _current_price(s, product.sku) or 0
            line_total = _line_total(qty_base, price, product.base_per_sale_unit)
            total += line_total
            s.add(OrderLine(order_id=order.id, version=1, line_no=n, sku=product.sku, qty_base=qty_base,
                            display_qty=item.qty, display_unit=item.unit or product.sale_unit,
                            unit_price_paisa=price, line_total_paisa=line_total, source_text=None,
                            match_method="history", price_locked_at=when))
        s.add(OrderVersion(order_id=order.id, version=1, reason="initial", subtotal_paisa=total,
                           total_paisa=total, created_by="import", created_at=when))
        customer = s.get(Customer, pid)
        customer.completed_orders += 1
        if when < customer.first_seen_at.replace(tzinfo=customer.first_seen_at.tzinfo or timezone.utc):
            customer.first_seen_at = when
        s.add(customer)
        report.rows_ok += len(lines)


APPLY = {"products": apply_products, "stock": apply_stock, "prices": apply_prices,
         "customers": apply_customers, "order_history": apply_order_history}
