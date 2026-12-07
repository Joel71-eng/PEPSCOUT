"""Always-available baselines. Any real model must beat the charge baseline."""
from __future__ import annotations

from typing import Dict, Iterable

from ..features import hydrophobic_fraction, hydrophobic_moment, net_charge, validate
from .base import Predictor


def _ramp(x: float, low: float, high: float) -> float:
    if high <= low:
        raise ValueError("ramp needs low < high")
    return max(0.0, min(1.0, (x - low) / (high - low)))


class ChargeBaseline(Predictor):
    """Trivial baseline: squash net charge into [0, 1] (charge 8 or more scores 1)."""

    name = "charge-baseline"
    version = "1"
    target = "activity"
    kind = "heuristic"

    def predict(self, sequences: Iterable[str]) -> Dict[str, float]:
        return {s: max(0.0, min(1.0, net_charge(validate(s)) / 8.0)) for s in sequences}


class HaemolysisProxy(Predictor):
    """Heuristic haemolysis RISK proxy: mean of a hydrophobicity ramp and a moment ramp.

    NOT a validated predictor. It exists so the safety objective and the
    mandatory haemolysis column are never empty. Replace or complement it with a
    real tool and report how they disagree.
    """

    name = "haemolysis-proxy"
    version = "1"
    target = "haemolysis"
    kind = "heuristic"

    def __init__(self, hydrophobic_fraction_range=(0.35, 0.65), moment_range=(0.3, 1.5)):
        self.hf = tuple(hydrophobic_fraction_range)
        self.moment = tuple(moment_range)

    def predict(self, sequences: Iterable[str]) -> Dict[str, float]:
        out = {}
        for s in sequences:
            s = validate(s)
            out[s] = 0.5 * _ramp(hydrophobic_fraction(s), *self.hf) + 0.5 * _ramp(hydrophobic_moment(s), *self.moment)
        return out
