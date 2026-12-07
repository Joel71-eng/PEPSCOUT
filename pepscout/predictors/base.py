"""Common predictor interface so any activity/haemolysis/toxicity tool can be plugged in."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict, Iterable, Tuple

TARGETS = ("activity", "haemolysis", "toxicity")


class ExternalToolError(RuntimeError):
    """An external predictor is missing, crashed or returned something unreadable."""


class Predictor(ABC):
    """Scores sequences in [0, 1].

    For target ``activity`` higher means more likely active. For ``haemolysis``
    and ``toxicity`` higher means MORE likely harmful. Scores are predictions,
    never measurements, and are not calibrated probabilities.
    """

    name = "unnamed"
    version = "0"
    target = "activity"
    kind = "heuristic"  # heuristic | model | external

    def available(self) -> Tuple[bool, str]:
        """(ok, reason). The pipeline continues without an unavailable predictor."""
        return True, ""

    @abstractmethod
    def predict(self, sequences: Iterable[str]) -> Dict[str, float]:
        """Return {sequence: score in [0, 1]}."""

    def provenance(self) -> dict:
        ok, reason = self.available()
        return {
            "tool": self.name, "version": self.version, "target": self.target,
            "kind": self.kind, "available": ok, "reason": reason,
        }
