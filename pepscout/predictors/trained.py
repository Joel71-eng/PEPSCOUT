"""A tiny logistic-regression model on descriptors, in pure Python.

Purpose: demonstrate the evaluation framework (cluster split, intervals,
baseline comparison). It is NOT a state-of-the-art predictor and must not be
oversold. Training is full-batch gradient descent from zero weights, so the
same data always gives the same model.
"""
from __future__ import annotations

import json
import math
from typing import Dict, Iterable, List, Sequence

from ..features import gravy, hydrophobic_fraction, hydrophobic_moment, net_charge, validate
from .base import Predictor

FEATURE_NAMES = ("charge", "hydrophobic_fraction", "moment", "length", "gravy")


def feature_vector(seq: str) -> List[float]:
    """Fixed, data-independent scaling so no test information leaks into the features."""
    s = validate(seq)
    return [
        net_charge(s) / 8.0,
        hydrophobic_fraction(s),
        hydrophobic_moment(s) / 2.0,
        len(s) / 50.0,
        gravy(s) / 4.0,
    ]


def _sigmoid(z: float) -> float:
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


class LogisticDescriptorModel(Predictor):
    name = "logreg-descriptors"
    version = "1"
    target = "activity"
    kind = "model"

    def __init__(self, weights: Sequence[float] = None, bias: float = 0.0):
        self.weights = list(weights) if weights is not None else None
        self.bias = bias

    def fit(self, sequences: Sequence[str], labels: Sequence[int], epochs: int = 800,
            lr: float = 0.5, l2: float = 0.01) -> "LogisticDescriptorModel":
        if len(sequences) != len(labels) or not sequences:
            raise ValueError("need the same non-zero number of sequences and labels")
        if len(set(labels)) < 2:
            raise ValueError("training labels contain only one class")
        x = [feature_vector(s) for s in sequences]
        n, d = len(x), len(x[0])
        w, b = [0.0] * d, 0.0
        for _ in range(epochs):
            gw, gb = [0.0] * d, 0.0
            for xi, yi in zip(x, labels):
                err = _sigmoid(sum(wj * xj for wj, xj in zip(w, xi)) + b) - yi
                for j in range(d):
                    gw[j] += err * xi[j]
                gb += err
            for j in range(d):
                w[j] -= lr * (gw[j] / n + l2 * w[j])
            b -= lr * gb / n
        self.weights, self.bias = w, b
        return self

    def predict(self, sequences: Iterable[str]) -> Dict[str, float]:
        if self.weights is None:
            raise RuntimeError("model is not trained; call fit() or load()")
        return {
            s: _sigmoid(sum(w * v for w, v in zip(self.weights, feature_vector(s))) + self.bias)
            for s in sequences
        }

    def save(self, path) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"features": FEATURE_NAMES, "weights": self.weights, "bias": self.bias}, fh, indent=2)

    @classmethod
    def load(cls, path) -> "LogisticDescriptorModel":
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        return cls(d["weights"], d["bias"])
