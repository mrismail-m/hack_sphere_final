"""Stock sheets and daily ledger exports backed by the stored shop records."""

from __future__ import annotations

from collections import defaultdict
from contextlib import contextmanager
import csv
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import tempfile
from zoneinfo import ZoneInfo

from sqlmodel import Session, select
import xlsxwriter

from backend.app.config import get_settings
from backend.app.db import get_engine
from backend.app.domain import queries
from backend.app.models import Customer, LedgerEntry, Product

_STOCK = ("SKU", "Item", "Item (Urdu)", "Sale unit", "Available", "Base quantity", "Reorder at (base)",
          "Status", "Unit price (Rs)", "Stock value (Rs)")
_CREDIT = ("Time", "Transaction", "Order", "Version", "Customer", "Phone", "Entry",
           "Debit (Rs)", "Credit (Rs)", "Balance (Rs)")
_SALES = ("Time", "Transaction", "Order", "Version", "Customer", "Phone", "Entry", "Payment", "Net sale (Rs)")
_CURRENCY_FORMAT = '#,##0.00;[Red](#,##0.00);0.00'

Cell = str | int | Decimal | None


def _rs(paisa: int) -> Decimal:
    return (Decimal(paisa) / 100).quantize(Decimal("0.01"))


def _directory() -> Path:
    settings = get_settings()
    directory = settings.path(settings.outputs_dir)
    directory.mkdir(parents=True, exist_ok=True)
    return directory


@contextmanager
def _atomic(path: Path):
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as file:
        staged = Path(file.name)
    try:
        yield staged
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)


def _safe_csv(value: Cell) -> str:
    if value is None:
        return ""
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
        return "'" + value
    return str(value)


def _csv(path: Path, columns: tuple[str, ...], rows: list[tuple[Cell, ...]]) -> None:
    with _atomic(path) as staged, staged.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(columns)
        writer.writerows(map(_safe_csv, row) for row in rows)


def _sheet(workbook, name: str, columns: tuple[str, ...], rows: list[tuple[Cell, ...]]) -> None:
    sheet = workbook.add_worksheet(name)
    head = workbook.add_format({"bold": True, "font_name": "Aptos", "font_size": 10,
                                "bg_color": "#DCE9E1", "font_color": "#193A2F"})
    body = workbook.add_format({"font_name": "Aptos", "font_size": 10, "valign": "vcenter"})
    amount = workbook.add_format({"font_name": "Aptos", "font_size": 10, "num_format": _CURRENCY_FORMAT})
    sheet.freeze_panes(1, 0)
    sheet.write_row(0, 0, columns, head)
    sheet.set_row(0, 19)
    if rows:
        sheet.autofilter(0, 0, len(rows), len(columns) - 1)
    for index, heading in enumerate(columns):
        longest = max((len(str(row[index])) for row in rows if row[index] is not None), default=0)
        sheet.set_column(index, index, min(42, max(len(heading) + 2, longest + 2)))
    for row_number, row in enumerate(rows, 1):
        for index, cell in enumerate(row):
            sheet.write(row_number, index, cell, amount if isinstance(cell, Decimal) else body)
    if "Status" in columns and rows:
        status = columns.index("Status")
        for label, tint in (("OUT", "#F7D9D4"), ("LOW", "#FFF0CC")):
            sheet.conditional_format(1, status, len(rows), status, {
                "type": "text", "criteria": "containing", "value": label,
                "format": workbook.add_format({"bg_color": tint, "bold": True}),
            })


def _workbook(path: Path, sheets: list[tuple[str, tuple[str, ...], list[tuple[Cell, ...]]]]) -> None:
    with _atomic(path) as staged:
        with xlsxwriter.Workbook(staged, {"strings_to_formulas": False, "strings_to_urls": False}) as book:
            for name, columns, rows in sheets:
                _sheet(book, name, columns, rows)


def _stock_rows() -> list[tuple[Cell, ...]]:
    with Session(get_engine()) as session:
        units = {p.sku: p.base_per_sale_unit for p in session.exec(select(Product)).all()}
    rows = []
    for item in queries.get_stock():
        price = item["price_paisa"]
        size = units.get(item["sku"])
        value = None
        if price is not None and size:
            base = max(item["available_base"], 0)
            value = _rs(int((Decimal(price) * base / size).quantize(Decimal("1"), rounding=ROUND_HALF_UP)))
        rows.append((
            item["sku"], item["name"], item["name_ur"], item["sale_unit"], item["available_display"],
            item["available_base"], item["reorder_level_base"], item["status"],
            _rs(price) if price is not None else None, value,
        ))
    return rows


def export_stock(format: str = "xlsx") -> Path:
    if format not in {"xlsx", "csv"}:
        raise ValueError("Unsupported stock format")
    now = datetime.now(ZoneInfo(get_settings().timezone))
    path = _directory() / f"stock_{now:%Y%m%d_%H%M%S_%f}.{format}"
    rows = _stock_rows()
    if format == "csv":
        _csv(path, _STOCK, rows)
    else:
        _workbook(path, [("Stock", _STOCK, rows)])
    return path


def _ledger_rows(day: date) -> tuple[list[tuple[Cell, ...]], list[tuple[Cell, ...]], dict[str, int]]:
    local = ZoneInfo(get_settings().timezone)
    start = datetime.combine(day, time.min, tzinfo=local)
    end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=local)
    upper = end.astimezone(UTC)
    credit = []
    sales = []
    totals = {"Net sales": 0, "Net credit sales": 0, "Net cash sales": 0}
    balances: dict[str, int] = defaultdict(int)
    with Session(get_engine()) as session:
        people = {person.id: (person.name or person.id, person.phone_masked)
                  for person in session.exec(select(Customer)).all()}
        entries = session.exec(
            select(LedgerEntry).where(LedgerEntry.created_at < upper).order_by(LedgerEntry.created_at, LedgerEntry.id)
        ).all()
        methods = {
            (entry.txn_id, entry.order_id, entry.version, entry.kind): "Credit" if entry.account == "AR" else "Cash"
            for entry in entries if entry.account in {"AR", "CASH"} and entry.kind in {"credit_sale", "cash_sale", "reversal"}
        }
        for entry in entries:
            created = entry.created_at if entry.created_at.tzinfo else entry.created_at.replace(tzinfo=UTC)
            entered = created.astimezone(local)
            customer, phone = people.get(entry.customer_id, (entry.customer_id, None))
            base = (entered.strftime("%H:%M:%S"), entry.txn_id, entry.order_id, entry.version, customer, phone, entry.kind)
            if entry.account == "AR":
                debit = entry.amount_paisa if entry.direction == "debit" else 0
                credit_amount = entry.amount_paisa if entry.direction == "credit" else 0
                balances[entry.customer_id] += debit - credit_amount
                if start <= entered < end:
                    credit.append((*base, _rs(debit), _rs(credit_amount), _rs(balances[entry.customer_id])))
            if entry.account == "SALES" and start <= entered < end:
                net = entry.amount_paisa if entry.direction == "credit" else -entry.amount_paisa
                method = methods.get((entry.txn_id, entry.order_id, entry.version, entry.kind))
                totals["Net sales"] += net
                if method:
                    totals[f"Net {method.lower()} sales"] += net
                sales.append((*base, method, _rs(net)))
    return sales, credit, totals


def export_ledger(day: date, format: str = "xlsx") -> Path:
    if format not in {"xlsx", "csv"}:
        raise ValueError("Unsupported ledger format")
    path = _directory() / f"ledger_{day:%Y%m%d}.{format}"
    sales, credit, totals = _ledger_rows(day)
    if format == "csv":
        _csv(path, _CREDIT, credit)
    else:
        _workbook(path, [
            ("Sales", _SALES, sales),
            ("Credit ledger", _CREDIT, credit),
            ("Summary", ("Metric", "Value"), [
                ("Shop day", day.isoformat()), *[(label, _rs(value)) for label, value in totals.items()],
            ]),
        ])
    return path
