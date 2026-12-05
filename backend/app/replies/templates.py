"""Localized, deterministic WhatsApp copy from domain reply facts."""

from __future__ import annotations

from collections.abc import Mapping
import re
from typing import Any

from backend.app.safety.redact import redact

Copy = tuple[str, str, str]

# Copy is ordered English, Roman Urdu, then Urdu.
MESSAGES: dict[str, Copy] = {
    "greeting_consent": ("This is the automated ordering assistant for {shop_name}.",
        "{shop_name} ka automated order assistant. Apna order bhej dein.",
        "یہ {shop_name} کا خودکار آرڈر اسسٹنٹ ہے۔ اپنا آرڈر بھیج دیں۔"),
    "ask_item_choice": ("Which {item_text} would you like?{details}", "{item_text} mein kaunsa chahiye?{details}",
        "آپ کو کون سا {item_text} چاہیے؟{details}"),
    "item_unavailable": ("We don't stock {item_text}. Would you like one of these options?{details}",
        "{item_text} stock mein nahi. In mein se koi chahiye?{details}", "{item_text} دستیاب نہیں۔ ان میں سے کچھ چاہیے؟{details}"),
    "item_no_candidates": ("We don't stock {item_text}. Would you like to remove it?",
        "{item_text} stock mein nahi. Kya isay hata dein?", "{item_text} دستیاب نہیں۔ کیا اسے نکال دیں؟"),
    "ask_did_you_mean": ("Did you mean {suggestion} at {price}?", "Aap ka matlab {suggestion} ({price}) tha?",
        "کیا آپ کی مراد {suggestion} ({price}) تھی؟"),
    "ask_history_confirm": ("Your last selection:{details}\nWould you like these again?",
        "Pichli selection:{details}\nYehi dobara chahiye?", "آپ کی پچھلی اشیا:{details}\nکیا یہی دوبارہ چاہییں؟"),
    "ask_substitute": ("{original} is out of stock. {substitute} is {price} per unit{difference}. Take {quantity} instead?",
        "{original} stock mein nahi. {substitute} {price} fi unit hai{difference}. Is ki {quantity} lein?",
        "{original} دستیاب نہیں۔ {substitute} کی قیمت فی یونٹ {price} ہے{difference}۔ کیا اس کی {quantity} چاہیے؟"),
    "ask_quantity": ("How much {item_name} do you need?", "{item_name} kitna chahiye?", "{item_name} کتنی مقدار میں چاہیے؟"),
    "ask_unit_conflict": ("For {item_name}, did you mean {first} ({first_price}) or {second} ({second_price})?",
        "{item_name} ke liye {first} ({first_price}) chahiye ya {second} ({second_price})?",
        "{item_name} کے لیے {first} ({first_price}) چاہیے یا {second} ({second_price})؟"),
    "ask_unit_ambiguous": ("Which unit should I use for {item_name}{unit}?",
        "{item_name}{unit} ki unit kya hai?", "{item_name}{unit} کس اکائی میں چاہیے؟"),
    "ask_qty_sanity": ("You asked for {asked} of {item_name}. Did you mean {suggested}?",
        "{item_name} ki {asked} likhi hai. Kya {suggested} chahiye?", "آپ نے {item_name} کی {asked} لکھی ہے۔ کیا {suggested} چاہیے؟"),
    "ask_exceeds_stock": ("Only {available} of {item_name} is available. What would you like to do?",
        "{item_name} sirf {available} hai. Kya karein?", "{item_name} کی صرف {available} دستیاب ہے۔ کیا کریں؟"),
    "ask_low_confidence_line": ("Could you clarify this item: “{raw_span}”?",
        "Is item ko wazeh kar dein: “{raw_span}”?", "یہ آئٹم واضح کر دیں: “{raw_span}”؟"),
    "ask_duplicate": ("A similar order came in recently ({seconds_ago}s ago). Send this one too?",
        "Aisa order abhi aaya tha ({seconds_ago} sec pehle). Ye bhi bhej dein?", "ایسا آرڈر ابھی آیا تھا ({seconds_ago} سیکنڈ پہلے)۔ کیا یہ بھی بھیج دیں؟"),
    "ask_credit_limit": ("Order {total} · Balance {balance} · Limit {limit}. How should we proceed?",
        "Order {total} · Baqaya {balance} · Had {limit}. Kya karein?", "آرڈر {total} · بقایا {balance} · حد {limit}۔ کیا کریں؟"),
    "confirm_summary": ("*Review order {order_id}*{details}\n> *Total: {total}*",
        "*Order {order_id} check kar lein*{details}\n> *Total: {total}*",
        "*آرڈر {order_id} دیکھ لیں*{details}\n> *کل: {total}*"),
    "order_confirmed": ("Order {order_id} confirmed. Total: {total}.", "Order {order_id} confirm ho gaya. Total: {total}.",
        "آرڈر {order_id} کی تصدیق ہو گئی۔ کل: {total}۔"),
    "v2_diff": ("*Order {order_id} updated · v{version}*{details}\n> Total: ~{before}~ → *{after}* ({delta})",
        "*Order {order_id} update · v{version}*{details}\n> Total: ~{before}~ → *{after}* ({delta})",
        "*آرڈر {order_id} میں تبدیلی · v{version}*{details}\n> کل: ~{before}~ ← *{after}* ({delta})"),
    "edit_blocked_packed": ("Order {order_id} is packed. The shop owner will review your change.",
        "Order {order_id} pack ho chuka hai. Owner aap ki tabdeeli dekhen ge.",
        "آرڈر {order_id} پیک ہو چکا ہے۔ دکاندار آپ کی تبدیلی دیکھیں گے۔"),
    "holding_owner": ("I’ve passed this to the shop owner for review.",
        "Aap ki baat owner ko bhej di hai.", "آپ کی درخواست دکاندار کو بھیج دی گئی ہے۔"),
    "owner_result": ("The shop owner has {outcome} your request{order_suffix}.",
        "Owner ne aap ki request {outcome} kar di{order_suffix}.", "دکاندار نے آپ کی درخواست {outcome} کر دی{order_suffix}۔"),
    "cancelled": ("Your order{order_suffix} was cancelled.",
        "Aap ka order{order_suffix} cancel ho gaya.", "آپ کا آرڈر{order_suffix} منسوخ ہو گیا۔"),
    "price_info": ("{item_name}: {price}{unit}. {available}",
        "{item_name}: {price}{unit}. {available}", "{item_name}: {price}{unit}۔ {available}"),
    "balance_info": ("Outstanding balance: {balance}. Credit limit: {limit}.",
        "Baqaya: {balance}. Udhaar ki had: {limit}.", "بقایا: {balance}۔ ادھار کی حد: {limit}۔"),
    "rate_limited": ("Please wait a moment before sending another message.",
        "Dobara message bhejne se pehle thora intezar karein.", "دوبارہ پیغام بھیجنے سے پہلے تھوڑا انتظار کریں۔"),
    "media_rejected": ("Could you type out the items in your order?",
        "Apna order type kar dein.", "اپنا آرڈر لکھ کر بھیج دیں۔"),
    "voice_unclear": ("Could you type your voice order?", "Voice order type kar dein.", "اپنا وائس آرڈر لکھ کر بھیج دیں۔"),
    "photo_unclear": ("Could you type the items from the photo?", "Photo ke items type kar dein.", "تصویر میں موجود اشیا لکھ کر بھیج دیں۔"),
    "sorry_retry": ("Could you send your order again?", "Apna order dobara bhej dein?", "اپنا آرڈر دوبارہ بھیج دیں؟"),
    "ask_what_change": ("What would you like to change?", "Kya badalna hai?", "آپ کیا بدلنا چاہتے ہیں؟"),
    "no_history": ("I don’t have an earlier order to repeat. What would you like?",
        "Pichla order nahi mila. Aap ko kya chahiye?", "پرانا آرڈر نہیں ملا۔ آپ کو کیا چاہیے؟"),
    "safe_fallback": ("I couldn't display the order details. Please contact the shop.",
        "Order ki details nahi dikha saka. Dukan se rabta karein.",
        "آرڈر کی تفصیل نہیں دکھا سکا۔ دکان سے رابطہ کریں۔"),
}


def localized(copy: Copy, language: str) -> str:
    return copy[0 if language == "english" else 2 if language == "urdu" else 1]


def money(paisa: int) -> str:
    if isinstance(paisa, bool) or not isinstance(paisa, int):
        raise ValueError("Reply money must be integer paisa")
    whole, fraction = divmod(abs(paisa), 100)
    amount = f"{whole:,}.{fraction:02d}" if fraction else f"{whole:,}"
    return f"{'-' if paisa < 0 else ''}Rs {amount}"


def literal(value: Any, limit: int = 160) -> str:
    if value is None:
        return ""
    return " ".join(re.sub(r"[*_`~>]", "", redact(str(value))).split())[:limit]


def _name(row: Mapping, language: str) -> str:
    name = row.get("name_ur") if language == "urdu" else None
    return literal(name or row.get("name") or row.get("sku"))


def _details(rows: list[str]) -> str:
    return "\n" + "\n".join(rows) if rows else ""


def _line(row: Mapping, language: str) -> str:
    qty = literal(row.get("qty_display") or row.get("qty_base"))
    amount = row.get("line_total", row.get("price"))
    rate = f" × {money(row['unit_price'])}" if row.get("unit_price") is not None else ""
    cost = f" · {money(amount)}" if amount is not None else ""
    note = f" ({literal(row['note'])})" if row.get("note") else ""
    return f"- *{_name(row, language)}* {qty}{rate}{cost}{note}".rstrip()


def _credit(facts: Mapping, lang: str, *, delta: bool = False) -> str:
    if facts.get("payment_mode") == "cash":
        return "\n> " + localized(("Payment: cash", "Adaigi: cash", "ادائیگی: نقد"), lang)
    if facts.get("balance_after") is None or facts.get("limit") is None:
        return ""
    label = localized(("Credit", "Udhaar", "ادھار"), lang)
    before = f"{money(facts['balance_before'])} → " if delta and facts.get("balance_before") is not None else ""
    return f"\n> {label}: {before}{money(facts['balance_after'])} / {money(facts['limit'])}"


def _diff(facts: Mapping, lang: str) -> str:
    rows = []
    for row in facts.get("removed", []):
        rows.append("~" + _line(row, lang).removeprefix("- ").replace("*", "") + "~")
    for row in facts.get("changed", []):
        prior = {
            **row, "qty_display": row.get("qty_display_before") or row.get("qty_base_before"),
            "line_total": row.get("line_total_before"),
        }
        rows.append("~" + _line(prior, lang).removeprefix("- ").replace("*", "") +
                    "~ → " + _line(row, lang).removeprefix("- "))
    rows.extend("+ " + _line(row, lang).removeprefix("- ") for row in facts.get("added", []))
    rows.extend(_line(row, lang) for row in facts.get("unchanged", []))
    return _details(rows)


def _substitute_difference(amount: int, lang: str) -> str:
    if not amount:
        return localized((" (same total)", " (wahi total)", " (کل قیمت وہی ہے)"), lang)
    direction = localized(
        ("cheaper in total", "kam kul qeemat", "کل میں کم") if amount < 0 else
        ("more in total", "zyada kul qeemat", "کل میں زیادہ"), lang,
    )
    return f" ({money(abs(amount))} {direction})"


def render_text(key: str, facts: Mapping, lang: str) -> str:
    fields = {name: literal(facts.get(name)) for name in
              ("shop_name", "item_text", "item_name", "raw_span", "seconds_ago", "order_id", "version", "outcome")}
    for amount in ("price", "total", "balance", "limit"):
        if facts.get(amount) is not None:
            fields[amount] = money(facts[amount])
    suffix = ""
    if key == "ask_item_choice":
        options = facts.get("candidates", [])[:10]
        fields["details"] = _details([
            _line({**row, "qty_display": row.get("unit")}, lang) for row in options
        ])
        if facts.get("unknown"):
            key = "item_unavailable" if options else "item_no_candidates"
    elif key == "ask_did_you_mean":
        fields["suggestion"] = _name(facts["suggestion"], lang)
        fields["price"] = money(facts["suggestion"]["price"])
    elif key == "ask_history_confirm":
        fields["details"] = _details([_line(row, lang) for row in facts["lines"]])
    elif key == "ask_substitute":
        fields.update(
            original=_name(facts["original"], lang), substitute=_name(facts["substitute"], lang),
            price=money(facts["substitute"]["price"]),
            difference=_substitute_difference(facts.get("line_diff", facts["diff"]), lang),
            quantity=literal(facts.get("qty_display")) or localized(("it", "yeh", "یہ"), lang),
        )
    elif key == "ask_unit_conflict":
        fields.update(first=literal(facts["a"]["qty_display"]), first_price=money(facts["a"]["price"]),
                      second=literal(facts["b"]["qty_display"]), second_price=money(facts["b"]["price"]))
    elif key == "ask_unit_ambiguous":
        fields["unit"] = f" ({literal(facts['unit_text'])})" if facts.get("unit_text") else ""
    elif key == "ask_qty_sanity":
        fields.update(asked=literal(facts["asked"]["qty_display"]), suggested=literal(facts["suggested"]["qty_display"]))
    elif key == "ask_exceeds_stock":
        fields["available"] = literal(facts["available"]["qty_display"])
    elif key == "confirm_summary":
        fields["details"] = _details([_line(row, lang) for row in facts["lines"]])
        suffix = _credit(facts, lang, delta=True)
        if facts.get("delivery"):
            label = localized(("Delivery", "Delivery", "ترسیل"), lang)
            suffix += f"\n> {label}: {literal(facts['delivery'])}"
    elif key == "v2_diff":
        delta = facts["delta"]
        fields.update(details=_diff(facts, lang), before=money(facts["total_before"]),
                      after=money(facts["total_after"]), delta=("+" if delta > 0 else "") + money(delta))
        suffix = _credit(facts, lang)
    elif key in {"owner_result", "cancelled"}:
        fields["order_suffix"] = f" ({fields['order_id']})" if fields["order_id"] else ""
        if key == "owner_result" and facts.get("text"):
            return literal(facts["text"], 1000)
    elif key == "price_info":
        item = facts["item"]
        price = item.get("price")
        availability = item.get("available")
        if isinstance(availability, bool):
            availability = localized(
                ("In stock", "Stock mein hai", "دستیاب ہے") if availability else
                ("Out of stock", "Stock mein nahi", "دستیاب نہیں"), lang,
            )
        fields.update(item_name=_name(item, lang), price=money(price) if price is not None else "—",
                      unit=f"/{literal(item['unit'])}" if item.get("unit") else "",
                      available=literal(availability))
    elif key == "ask_what_change" and facts.get("no_history"):
        key = "no_history"

    return localized(MESSAGES[key], lang).format_map(fields) + suffix
