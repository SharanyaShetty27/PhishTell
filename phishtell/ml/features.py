"""Turns a link into numbers. Training and live scans both use this file, so they always match.

Two things are left out on purpose. In the 2019 training data most phishing links used http and
few used www, so a model could score well by checking only those. Neither is a fair sign today.
"""

from __future__ import annotations

import html
import math
import re
from collections import Counter
from zlib import crc32

HASH_SIZE = 2**15
NGRAM_SIZES = (3, 4, 5)

NUMBER_NAMES = (
    "host length",
    "path length",
    "query length",
    "dots in the host",
    "hyphens in the host",
    "digits in the host",
    "digits in the path",
    "folders in the path",
    "query parameters",
    "symbols",
    "randomness of the host",
    "long hexadecimal strings",
)


def clean(url: str) -> tuple[str, str]:
    """Return (host, rest) without the scheme, www or a final slash."""
    text = html.unescape(url.strip()).lower()
    text = re.sub(r"^[a-z][a-z0-9+.-]*://", "", text)
    text = re.sub(r"^www\d?\.", "", text)
    host, slash, rest = re.match(r"([^/?#]*)([/?#]?)(.*)", text, re.S).groups()
    return host.rsplit("@", 1)[-1], (slash + rest).rstrip("/")


def entropy(text: str) -> float:
    if not text:
        return 0.0
    return -sum(n / len(text) * math.log2(n / len(text)) for n in Counter(text).values())


def numbers(host: str, rest: str) -> list[float]:
    path, _, query = rest.partition("?")
    return [
        min(len(host) / 40, 3),
        min(len(path) / 60, 3),
        min(len(query) / 80, 3),
        min(host.count(".") / 3, 3),
        min(host.count("-") / 2, 3),
        min(sum(c.isdigit() for c in host) / 5, 3),
        min(sum(c.isdigit() for c in path) / 15, 3),
        min(path.count("/") / 4, 3),
        min(query.count("=") / 3, 3),
        min(sum(c in "@%~!;,$" for c in rest) / 5, 3),
        entropy(host) / 4,
        min(len(re.findall(r"[0-9a-f]{16,}", rest)), 3),
    ]


def features(url: str) -> dict[int, float]:
    """Return {index: value}. Text pieces come first, then the numbers above."""
    host, rest = clean(url)
    counts: Counter[int] = Counter()
    for tag, text in (("h", f"^{host}$"), ("p", rest[:300])):
        for size in NGRAM_SIZES:
            for start in range(len(text) - size + 1):
                counts[crc32((tag + text[start : start + size]).encode()) % HASH_SIZE] += 1
    values = {index: 1 + math.log(count) for index, count in counts.items()}
    length = math.sqrt(sum(v * v for v in values.values())) or 1.0
    vector = {index: v / length for index, v in values.items()}
    for offset, number in enumerate(numbers(host, rest)):
        if number:
            vector[HASH_SIZE + offset] = number
    return vector
