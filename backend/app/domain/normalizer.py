"""Roman Urdu / Urdu text normalizer and phonetic key (arch §7.1).

normalize():    cleaned, comparable text ("Doodh wala!" -> "doodh").
phonetic_key(): spelling-variant-insensitive key ("cheeni" / "chini" / "cheenee" -> "chini").
"""
import re
import unicodedata

from backend.app.config import units

# Arabic yeh/kaf/heh -> Urdu yeh/kaf/heh, so both keyboards produce the same text.
_URDU_LETTERS = str.maketrans({"ي": "ی", "ى": "ی", "ك": "ک", "ه": "ہ", "ة": "ہ"})
# Postpositions and fillers dropped at the edges of a phrase ("doodh wala" -> "doodh").
EDGE_WORDS = frozenset("ko ka ki ke wala wali wale walay bhi aur zara please plz".split())
_PLURAL_ENDINGS = ("ein", "on")


def to_ascii_digits(text: str) -> str:
    table = units().get("digits") or {}
    for digits in table.values():
        text = text.translate(str.maketrans(digits, "0123456789"))
    return text


def _tokens(text: str) -> list[str]:
    text = unicodedata.normalize("NFKC", text).translate(_URDU_LETTERS)
    text = to_ascii_digits(text).lower().replace("'", "").replace("’", "")
    text = re.sub(r"[^\w\s./½]", " ", text).replace("_", " ")
    urdu = units().get("urdu_script") or {}
    return [urdu.get(t, t) for t in text.split()]


def normalize(text: str) -> str:
    tokens = [re.sub(r"(.)\1{2,}", r"\1\1", t) for t in _tokens(text)]  # "chaaaawal" -> "chaawal"
    while tokens and tokens[0] in EDGE_WORDS:
        tokens.pop(0)
    while tokens and tokens[-1] in EDGE_WORDS:
        tokens.pop()
    return " ".join(tokens)


def _phonetic_token(t: str) -> str:
    if not t.isascii() or not t.isalpha():
        return t
    t = t.replace("kh", "k").replace("ee", "i").replace("oo", "u").replace("aa", "a")
    t = re.sub(r"(ey|ay|a)$", "e", t)  # anday / andey / anda -> ande
    t = t.replace("w", "v").replace("q", "k").replace("dh", "d").replace("z", "j")
    t = re.sub(r"(.)\1+", r"\1", t)
    for end in _PLURAL_ENDINGS:
        if len(t) > len(end) + 3 and t.endswith(end):
            t = t[: -len(end)]
            break
    return t


def phonetic_key(text: str) -> str:
    return " ".join(_phonetic_token(t) for t in normalize(text).split())
