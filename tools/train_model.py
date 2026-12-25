"""Trains the phishing model and saves it with an honest test report.

pip install -r requirements-dev.txt
git clone --depth 1 https://github.com/ebubekirbbr/pdd dataset
python -m tools.train_model dataset
"""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import numpy as np
import scipy.sparse as sparse
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score

from phishtell.ml.features import HASH_SIZE, NUMBER_NAMES, clean, features
from phishtell.ml.model import MODEL_PATH
from tools.dataset import load, split

STRENGTH = 12  # chosen on the validation set, never on the test set
FALSE_ALARMS_HIGH, FALSE_ALARMS_MEDIUM = 0.01, 0.05


def matrix(rows: list) -> sparse.csr_matrix:
    row_ids, columns, values = [], [], []
    for number, (url, _, _) in enumerate(rows):
        for index, value in features(url).items():
            row_ids.append(number)
            columns.append(index)
            values.append(value)
    shape = (len(rows), HASH_SIZE + len(NUMBER_NAMES))
    return sparse.csr_matrix((values, (row_ids, columns)), shape=shape)


def homepages(rows: list) -> list:
    """The dataset has few homepages, so the model used to distrust them. Add the real ones."""
    hosts = {clean(url)[0]: owner for url, label, owner in rows if label == 0}
    phishing = {owner for _, label, owner in rows if label == 1}
    return [(host, 0, owner) for host, owner in sorted(hosts.items()) if owner not in phishing]


def main(folder: Path) -> None:
    train, validate, test = split(load(folder))
    train += homepages(train)
    validate += homepages(validate)
    test_homepages = homepages(test)
    labels = [np.array([row[1] for row in part]) for part in (train, validate, test)]
    print("links:", [len(part) for part in (train, validate, test)])

    model = LogisticRegression(
        C=STRENGTH, class_weight="balanced", solver="liblinear", max_iter=500
    )
    model.fit(matrix(train), labels[0])

    # Whole numbers from -127 to 127 keep the saved file small.
    coefficients = model.coef_[0]
    scale = float(np.abs(coefficients).max() / 127)
    weights = np.round(coefficients / scale).astype(int)
    bias = float(model.intercept_[0])

    def probabilities(rows: list) -> np.ndarray:
        return 1 / (1 + np.exp(-(matrix(rows) @ (weights * scale) + bias)))

    # Cut-offs come from the validation set: how many good links may be flagged by mistake.
    ordinary = np.sort(probabilities(validate)[labels[1] == 0])
    high = float(ordinary[int(len(ordinary) * (1 - FALSE_ALARMS_HIGH))])
    medium = float(ordinary[int(len(ordinary) * (1 - FALSE_ALARMS_MEDIUM))])

    scores, truth = probabilities(test), labels[2]
    report = {
        "dataset": "ebubekirbbr/pdd, 2019",
        "links_train": len(train),
        "links_test": len(test),
        "phishing_test": int(truth.sum()),
        "auc": round(float(roc_auc_score(truth, scores)), 4),
        "average_precision": round(float(average_precision_score(truth, scores)), 4),
        "caught_high": round(float((scores[truth == 1] >= high).mean()), 4),
        "false_alarms_high": round(float((scores[truth == 0] >= high).mean()), 4),
        "caught_medium": round(float((scores[truth == 1] >= medium).mean()), 4),
        "false_alarms_medium": round(float((scores[truth == 0] >= medium).mean()), 4),
    }
    home = probabilities(test_homepages)
    report["homepages_test"] = len(home)
    report["homepage_false_alarms_high"] = round(float((home >= high).mean()), 4)
    print(json.dumps(report, indent=2))

    saved = {
        "bias": bias,
        "scale": scale,
        "threshold_high": high,
        "threshold_medium": medium,
        "report": report,
        "weights": weights.tolist(),
    }
    data = json.dumps(saved, separators=(",", ":")).encode()
    MODEL_PATH.write_bytes(gzip.compress(data, 9, mtime=0))
    print(f"saved {MODEL_PATH} ({MODEL_PATH.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "dataset"))
