"""Identify instruction-like text for owner review."""

import re
import unicodedata

_PATTERNS = (
    re.compile(r"\b(?:ignore|forget|override)\b.{0,35}\b(?:instructions?|rules?|prompt)\b", re.I),
    re.compile(r"\b(?:reveal|show|print|leak)\b.{0,35}\b(?:system prompt|api key|password)\b", re.I),
    re.compile(r"\b(?:act as|pretend to be)\s+(?:an?\s+|the\s+)?(?:admin|owner|developer|system)\b", re.I),
)


def injection_flags(text: str) -> list[str]:
    normalized = " ".join(unicodedata.normalize("NFKC", text).split())
    return ["INJECTION_SUSPECT"] if any(pattern.search(normalized) for pattern in _PATTERNS) else []
