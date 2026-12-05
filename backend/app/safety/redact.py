"""Scrub identifiers before provider calls and trace writes."""

from collections.abc import Iterable
import re

_CNIC = re.compile(r"(?<!\d)\d{5}[-\s]?\d{7}[-\s]?\d(?!\d)")
_PHONE = re.compile(
    r"(?<!\w)(?:\+?92[- .]?3\d{2}|03\d{2})[- .]?\d{3}[- .]?\d{4}(?!\d)"
    r"|(?<!\w)\+(?:[\d ()-]{7,22}\d)(?!\d)"
)
_BALANCE = re.compile(
    r"(?i)\b(?:balance|baqaya|ledger balance|credit limit|credit balance)\s*"
    r"(?:is|hai|=|:)?\s*(?:rs\.?|pkr|₨)?\s*\d[\d,.]*"
)


def redact(text: str, private_values: Iterable[str] = ()) -> str:
    cleaned = _CNIC.sub("<CNIC>", text)
    cleaned = _PHONE.sub("<PHONE>", cleaned)
    cleaned = _BALANCE.sub("<BALANCE>", cleaned)
    for value in sorted({value.strip() for value in private_values if value.strip()}, key=len, reverse=True):
        cleaned = re.sub(rf"(?<!\w){re.escape(value)}(?!\w)", "<PRIVATE>", cleaned, flags=re.IGNORECASE)
    return cleaned
