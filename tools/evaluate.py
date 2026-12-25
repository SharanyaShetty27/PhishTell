"""Measures the whole scanner, not just the model, on links the model never saw.

python -m tools.evaluate dataset
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

from phishtell.scanner import scan_url
from phishtell.scanner.engine import HIGH, MEDIUM
from phishtell.scanner.parser import InvalidURL
from tools.dataset import load, split
from tools.train_model import homepages

RESULTS = Path(__file__).parents[1] / "phishtell" / "data" / "evaluation.json"


def without_scheme_rule(result: dict) -> tuple[int, int]:
    """Return (rules only, combined). The http rule is left out: in 2019 it would be a giveaway."""
    rules = sum(f["points"] for f in result["findings"] if f["id"] != "no-https")
    return min(100, rules), min(100, rules + result["model"]["points"])


def main(folder: Path) -> None:
    _, _, test = split(load(folder))
    groups = {
        "phishing": [url for url, label, _ in test if label == 1],
        "ordinary": [url for url, label, _ in test if label == 0],
        "homepages": ["https://" + host for host, _, _ in homepages(test)],
    }
    summary = {}
    for name, urls in groups.items():
        scores = []
        for url in urls:
            try:
                scores.append(without_scheme_rule(scan_url(url)))
            except InvalidURL:
                continue  # dead endings and broken links
        total = len(scores)
        summary[name] = {
            "links": total,
            "rules_flagged": round(sum(r >= MEDIUM for r, _ in scores) / total, 4),
            "rules_high": round(sum(r >= HIGH for r, _ in scores) / total, 4),
            "flagged": round(sum(c >= MEDIUM for _, c in scores) / total, 4),
            "high": round(sum(c >= HIGH for _, c in scores) / total, 4),
        }
    print(json.dumps(summary, indent=2))
    RESULTS.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if importlib.util.find_spec("sklearn") is None:
        raise SystemExit("Run this first: pip install -r requirements-dev.txt")
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "dataset"))
