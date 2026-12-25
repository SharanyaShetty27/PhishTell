"""Loads the trained weights and gives a phishing probability.

The model is logistic regression, stored as plain JSON. That keeps the app light (no
scikit-learn on the server) and avoids pickle files, which can run code when they are opened.
"""

from __future__ import annotations

import gzip
import json
import math
from functools import lru_cache
from pathlib import Path

from .features import features

MODEL_PATH = Path(__file__).with_name("model.json.gz")


@lru_cache(maxsize=1)
def _load() -> dict:
    with gzip.open(MODEL_PATH, "rt", encoding="utf-8") as file:
        return json.load(file)


def predict(url: str) -> dict:
    model = _load()
    weights, scale = model["weights"], model["scale"]
    total = model["bias"] + sum(weights[i] * scale * v for i, v in features(url).items())
    probability = 1 / (1 + math.exp(-max(-30.0, min(30.0, total))))
    if probability >= model["threshold_high"]:
        verdict = "suspicious"
    elif probability >= model["threshold_medium"]:
        verdict = "unsure"
    else:
        verdict = "ordinary"
    return {"probability": round(probability, 3), "verdict": verdict}


def report() -> dict:
    """The test results that were saved when the model was trained."""
    return _load()["report"]
