"""Order versions: v0 is the mutable draft; v>=1 are immutable snapshots with locked prices (arch §3, §9.1).

Edits after confirmation never touch an old version: they write v+1 with only the changed lines re-priced
(FR-5.2), and the per-SKU diff that the v2 message and highlighted invoice show (FR-5.3).
"""
from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlmodel import Session, delete, select

from backend.app.domain.pricing import price_line, price_order
from backend.app.models import OrderLine, OrderVersion, Product
from backend.app.models.common import utcnow

PKT = timezone(timedelta(hours=5))  # Asia/Karachi has no DST; avoids needing tzdata on Windows
LINE_FIELDS = ("sku", "qty_base", "display_qty", "display_unit", "unit_price_paisa", "pricing_rule",
               "line_total_paisa", "source_text", "match_method", "match_score", "substituted_from_sku")


def lines_of(session: Session, order_id: str, version: int) -> list[OrderLine]:
    return list(session.exec(
        select(OrderLine).where(OrderLine.order_id == order_id, OrderLine.version == version)
        .order_by(OrderLine.line_no)
    ).all())


def reprice_draft(session: Session, order_id: str) -> int:
    """Re-price every v0 line at today's prices (bulk over SKU totals). Returns the total in paisa."""
    lines = lines_of(session, order_id, 0)
    priced, total = price_order(session, [(ln.sku, ln.qty_base) for ln in lines])
    for ln, pl in zip(lines, priced):
        ln.unit_price_paisa, ln.pricing_rule, ln.line_total_paisa = pl.unit_price_paisa, pl.pricing_rule, \
            pl.line_total_paisa
        session.add(ln)
    return total


def next_line_no(session: Session, order_id: str, version: int = 0) -> int:
    return max((ln.line_no for ln in lines_of(session, order_id, version)), default=0) + 1


def snapshot(session: Session, order_id: str, from_version: int, to_version: int, reason: str,
             created_by: str, diff: dict[str, Any] | None = None) -> OrderVersion:
    """Copy lines of `from_version` into a new immutable version with prices locked now."""
    now = utcnow()
    src = lines_of(session, order_id, from_version)
    total = 0
    for ln in src:
        session.add(OrderLine(**{**ln.model_dump(), "version": to_version, "price_locked_at": now}))
        total += ln.line_total_paisa
    v = OrderVersion(order_id=order_id, version=to_version, reason=reason, subtotal_paisa=total,
                     total_paisa=total, diff_json=diff or {}, created_by=created_by, created_at=now)
    session.add(v)
    return v


def clear_draft(session: Session, order_id: str) -> None:
    session.exec(delete(OrderLine).where(OrderLine.order_id == order_id, OrderLine.version == 0))


# ---------- edits after confirmation ----------

def line_dicts(lines: list[OrderLine]) -> list[dict]:
    return [{k: getattr(ln, k) for k in LINE_FIELDS} for ln in lines]


def reprice_line(session: Session, line: dict) -> dict:
    """Today's price for a changed or added line, bulk re-checked on its new quantity (D-012)."""
    pl = price_line(session, line["sku"], line["qty_base"])
    return {**line, "unit_price_paisa": pl.unit_price_paisa, "pricing_rule": pl.pricing_rule,
            "line_total_paisa": pl.line_total_paisa}


def write_version(session: Session, order_id: str, version: int, lines: list[dict], reason: str,
                  created_by: str, delivery_date: date | None, diff: dict[str, Any]) -> OrderVersion:
    now = utcnow()
    for n, ln in enumerate(lines, start=1):
        session.add(OrderLine(order_id=order_id, version=version, line_no=n, price_locked_at=now, **ln))
    total = sum(ln["line_total_paisa"] for ln in lines)
    v = OrderVersion(order_id=order_id, version=version, reason=reason, subtotal_paisa=total, total_paisa=total,
                     delivery_date=delivery_date, diff_json=diff, created_by=created_by, created_at=now)
    session.add(v)
    return v


def _qty(line: dict) -> str:
    return f"{line['display_qty']} {line['display_unit']}".strip()


def diff_facts(session: Session, old: list[dict], new: list[dict]) -> dict[str, list[dict]]:
    """Per-SKU diff with names and display quantities, for the v2 message, invoice highlight and dashboard."""
    def name(sku: str) -> str:
        p = session.get(Product, sku)
        return p.name_en if p else sku

    before = {ln["sku"]: ln for ln in old}
    after = {ln["sku"]: ln for ln in new}
    out: dict[str, list[dict]] = {"changed": [], "removed": [], "added": [], "unchanged": []}
    for sku, ln in after.items():
        row = {"sku": sku, "name": name(sku), "qty_display": _qty(ln), "line_total": ln["line_total_paisa"]}
        if sku not in before:
            out["added"].append(row)
        elif (before[sku]["qty_base"], before[sku]["line_total_paisa"]) != (ln["qty_base"], ln["line_total_paisa"]):
            out["changed"].append({**row, "qty_before": _qty(before[sku]),
                                   "line_total_before": before[sku]["line_total_paisa"]})
        else:
            out["unchanged"].append(row)
    for sku, ln in before.items():
        if sku not in after:
            out["removed"].append({"sku": sku, "name": name(sku), "qty_display": _qty(ln),
                                   "line_total": ln["line_total_paisa"]})
    return out


DELIVERY_WORDS = {"aaj": 0, "today": 0, "abhi": 0, "kal": 1, "tomorrow": 1, "parson": 2, "parso": 2,
                  "day after tomorrow": 2, "day after": 2}


def parse_delivery(when: str | None, now: datetime) -> date | None:
    """'kal' / 'tomorrow' / 'parson' / ISO date -> date in shop time. None if unreadable (then we ask)."""
    if not when:
        return None
    text = when.strip().lower()
    today = now.astimezone(PKT).date()
    for words, days in sorted(DELIVERY_WORDS.items(), key=lambda kv: -len(kv[0])):
        if words in text.split() or text == words or text.startswith(words + " "):
            return today + timedelta(days=days)
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None
