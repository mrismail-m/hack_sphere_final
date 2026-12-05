"""Script detection and lightweight Roman Urdu identification."""

from dataclasses import asdict, dataclass
import re
from typing import Literal
import unicodedata

Language = Literal["urdu", "roman_urdu", "english", "mixed"]
_ROMAN_URDU = frozenset(
    "aaj aadha agli anday aur bhaij bhai bohat chahiye chawal chini cheeni "
    "darjan dedh dein doo doodh hai haan hum kal kar kardo kilo ki kya "
    "mein mujhe nahi paao pichli rakh sab saman thik thora wala wohi zyada udhaar bhej bhejo".split()
)
_ENGLISH = frozenset(
    "add and available buy cancel can change cheap credit deliver eggs give have hello "
    "how need order please price remove rice send stock sugar the tomorrow want what with yes".split()
)


@dataclass(frozen=True)
class Detection:
    primary_language: Language
    script: str
    code_switched: bool
    languages: tuple[str, ...]
    detector: str
    whisper_language: str

    def as_dict(self) -> dict:
        return asdict(self)


def detect_language(text: str, label: Language | None = None) -> Detection:
    letters = [char for char in text if char.isalpha()]
    scripts = {
        script
        for char in letters
        for script in ("ARABIC", "LATIN", "DEVANAGARI")
        if script in unicodedata.name(char, "")
    }
    tokens = set(re.findall(r"[a-z]+", text.lower()))
    urdu = "ARABIC" in scripts
    roman = bool(tokens & _ROMAN_URDU) or (not urdu and label == "roman_urdu")
    english = bool(tokens & _ENGLISH) or (not urdu and not roman and "LATIN" in scripts)
    languages = tuple(
        language for language, present in (("urdu", urdu), ("roman_urdu", roman), ("english", english))
        if present
    )
    mixed = len(languages) > 1 or (label == "mixed" and "LATIN" in scripts)
    primary: Language
    if mixed:
        primary = "mixed"
    elif urdu:
        primary = "urdu"
    elif roman:
        primary = "roman_urdu"
    elif english:
        primary = "english"
    else:
        primary = label if label is not None else "roman_urdu"
    return Detection(
        primary, "+".join(sorted(scripts)).lower() or "unknown", mixed, languages,
        "unicode+lexicon+model" if label else "unicode+lexicon",
        "en" if primary == "english" else "ur",
    )
