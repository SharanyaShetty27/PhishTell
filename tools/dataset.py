"""Loads the public phishing dataset and splits it without leaks.

Source: https://github.com/ebubekirbbr/pdd (2019). It has no licence file, so its links are not
included in this repository. Download it first:

    git clone --depth 1 https://github.com/ebubekirbbr/pdd dataset
"""

from __future__ import annotations

import json
import random
from pathlib import Path

import tldextract

from phishtell.ml.features import clean

_extract = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)


def load(folder: Path) -> list[tuple[str, int, str]]:
    """Return unique (url, label, owner) rows. Label 1 means phishing."""
    labels: dict[str, set[int]] = {}
    originals: dict[str, str] = {}
    for name, label in (("data_legitimate_36400.json", 0), ("data_phishing_37175.json", 1)):
        for url in json.loads((folder / "input" / name).read_text(encoding="utf-8")):
            key = "".join(clean(url))
            if key:
                labels.setdefault(key, set()).add(label)
                originals.setdefault(key, url)
    rows = []
    for key, seen in labels.items():
        if len(seen) == 1:  # drop links that appear in both lists
            host = clean(key)[0].split(":")[0]
            owner = _extract(host).top_domain_under_public_suffix or host
            rows.append((originals[key], seen.pop(), owner))
    return rows


def split(rows: list, seed: int = 7) -> tuple[list, list, list]:
    """Split 70/10/20 by domain owner, so no test domain is ever seen in training."""
    owners = sorted({owner for _, _, owner in rows})
    random.Random(seed).shuffle(owners)
    first, second = int(len(owners) * 0.7), int(len(owners) * 0.8)
    group = {o: 0 if i < first else 1 if i < second else 2 for i, o in enumerate(owners)}
    parts: tuple[list, list, list] = ([], [], [])
    for row in rows:
        parts[group[row[2]]].append(row)
    return parts
