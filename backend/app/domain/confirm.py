"""Confirmation gate (arch §4, D-019): an order is confirmed only by the Confirm tap of the current summary or a
text where every word is a confirmation word or filler. "haan lekin rice 5 kg" is an edit, not a yes.
"""
from backend.app.domain.normalizer import normalize

CONFIRM_WORDS = frozenset("haan han haa ji jee g ok okay oky theek thik theak hai bhej bhejo bhejdo do dein "
                          "de confirm confirmed yes yess yup done kar karo kardo".split()) | {"👍", "✅", "👌"}
FILLER_WORDS = frozenset("bhai sir please plz jaldi jee shukriya thanks thank you".split())
NO_WORDS = frozenset("nahi nahin na no nai mat cancel".split())


def _words(text: str) -> list[str]:
    return normalize(text).split()


def is_pure_confirmation(text: str | None) -> bool:
    words = _words(text or "")
    return bool(words) and all(w in CONFIRM_WORDS or w in FILLER_WORDS for w in words) and any(
        w in CONFIRM_WORDS for w in words)


def is_pure_no(text: str | None) -> bool:
    words = _words(text or "")
    return bool(words) and all(w in NO_WORDS or w in FILLER_WORDS for w in words) and any(w in NO_WORDS for w in words)
