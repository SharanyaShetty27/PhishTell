"""Spots links that imitate a known brand: paypa1.com, sbi-kyc.example, аpple.com and similar."""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).parents[1] / "data" / "brands.json"

# Letters from other alphabets that look like Latin ones.
HOMOGLYPHS = str.maketrans(
    {
        # Cyrillic
        "а": "a",
        "в": "b",
        "ԁ": "d",
        "е": "e",
        "һ": "h",
        "і": "i",
        "ј": "j",
        "к": "k",
        "ӏ": "l",
        "м": "m",
        "н": "h",
        "п": "n",
        "о": "o",
        "р": "p",
        "ԛ": "q",
        "г": "r",
        "ѕ": "s",
        "т": "t",
        "ѵ": "v",
        "ѡ": "w",
        "ԝ": "w",
        "х": "x",
        "у": "y",
        "з": "3",
        # Greek
        "α": "a",
        "β": "b",
        "ε": "e",
        "η": "n",
        "ι": "i",
        "κ": "k",
        "ν": "v",
        "ο": "o",
        "ρ": "p",
        "τ": "t",
        "υ": "u",
        "χ": "x",
        "γ": "y",
        "ω": "w",
        # Special Latin letters
        "ı": "i",
        "ɩ": "i",
        "ɡ": "g",
        "ʟ": "l",
        "ⅼ": "l",
        "ł": "l",
        "ø": "o",
    }
)
# Digits and symbols used in place of letters. "1" can stand for "l" or "i".
LOOKALIKE_CHARS = {"0": "o", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b", "$": "s", "@": "a"}
LOOKALIKE_PAIRS = (("rn", "m"), ("vv", "w"), ("cl", "d"), ("nn", "m"))

# Real words and companies that are one letter away from a brand.
NOT_TYPOS = {
    "finance",
    "tomato",
    "twister",
    "cloud",
    "goggles",
    "paypay",
    "outlooks",
    "walmarts",
    "banking",
    "charcoal",
    "factbook",
    "amazing",
    "amazonia",
    "telegraph",
    "statebanks",
    "coinbases",
}


@dataclass(frozen=True)
class Brand:
    name: str
    words: tuple[str, ...]
    domains: frozenset[str]
    common_word: bool


@dataclass(frozen=True)
class Imitation:
    brand: Brand
    kind: str  # "lookalike", "typo", "ending" or "name"
    found: str  # the piece of the link that matched
    word: str  # the brand word it resembles


@lru_cache(maxsize=1)
def load_brands() -> tuple[Brand, ...]:
    entries = json.loads(DATA.read_text(encoding="utf-8"))["brands"]
    return tuple(
        Brand(e["name"], tuple(e["words"]), frozenset(e["domains"]), e.get("common_word", False))
        for e in entries
    )


def official_brand(registered_domain: str) -> Brand | None:
    return next((b for b in load_brands() if registered_domain in b.domains), None)


def plain_letters(text: str) -> str:
    """Replace look-alike letters from other alphabets and strip accents."""
    text = text.lower().translate(HOMOGLYPHS)
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def spellings(token: str) -> set[str]:
    """Every plain spelling a token could be read as: paypa1 -> paypal, paypai."""
    base = plain_letters(token)
    swapped = "".join(LOOKALIKE_CHARS.get(c, c) for c in base)
    results = {base, swapped}
    for text in tuple(results):
        results |= {text.replace("1", "l"), text.replace("1", "i")}
    for text in tuple(results):
        for pair, letter in LOOKALIKE_PAIRS:
            results.add(text.replace(pair, letter))
    return results


def one_edit_apart(a: str, b: str) -> bool:
    """True for one added, missing, changed or swapped letter."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    start = 0
    while start < min(len(a), len(b)) and a[start] == b[start]:
        start += 1
    if len(a) == len(b):
        rest_a, rest_b = a[start + 1 :], b[start + 1 :]
        swapped = a[start : start + 2] == b[start : start + 2][::-1]
        return rest_a == rest_b or (swapped and a[start + 2 :] == b[start + 2 :])
    longer, shorter = (a, b) if len(a) > len(b) else (b, a)
    return longer[start + 1 :] == shorter[start:]


def find_imitation(label: str) -> Imitation | None:
    """Check one piece of a host, such as "sbi-kyc" or "paypa1", against every brand."""
    tokens = [t for t in re.split(r"[-_.]", label) if t]
    joined = re.sub(r"[-_.]", "", label)
    weaker: Imitation | None = None
    for brand in load_brands():
        for word in brand.words:
            for token in dict.fromkeys([*tokens, joined]):
                if token == word:
                    kind = "ending" if label == word else "name"
                    return Imitation(brand, kind, label if kind == "ending" else token, word)
                if len(word) >= 5 and word in spellings(token) - {token}:
                    return Imitation(brand, "lookalike", token, word)
                if token in NOT_TYPOS or not token.isascii():
                    continue
                if len(word) >= 6 and token[0] == word[0] and one_edit_apart(token, word):
                    weaker = weaker or Imitation(brand, "typo", token, word)
                elif len(word) >= 6 and not brand.common_word and word in token:
                    weaker = weaker or Imitation(brand, "name", token, word)
                elif len(word) >= 6:
                    disguised = next((s for s in spellings(token) if word in s), None)
                    if disguised and not brand.common_word:
                        weaker = weaker or Imitation(brand, "lookalike", token, word)
    return weaker
