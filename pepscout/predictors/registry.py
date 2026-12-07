"""Build the configured predictors by name."""
from __future__ import annotations

import os
from typing import Dict, List, Optional

from ..config import Config, ConfigError
from .base import TARGETS, Predictor
from .baseline import ChargeBaseline, HaemolysisProxy
from .cache import CachedPredictor
from .external import MacrelPredictor, MacrelRunner

KNOWN_NAMES = ("charge-baseline", "haemolysis-proxy", "macrel")


def build_predictors(cfg: Config, cache_dir: Optional[str] = None) -> Dict[str, List[Predictor]]:
    """Return {target: [predictors]} from ``cfg['predictors']``.

    External predictors are wrapped in a cache when ``cache_dir`` is given.
    """
    spec = cfg["predictors"]
    proxy = cfg["haemolysis_proxy"]
    runner = MacrelRunner(command=(spec.get("macrel") or {}).get("command", "macrel"))
    out: Dict[str, List[Predictor]] = {t: [] for t in TARGETS}
    for target in TARGETS:
        for name in spec.get(target) or []:
            if name == "charge-baseline" and target == "activity":
                pred: Predictor = ChargeBaseline()
            elif name == "haemolysis-proxy" and target == "haemolysis":
                pred = HaemolysisProxy(proxy["hydrophobic_fraction"], proxy["moment"])
            elif name == "macrel" and target in ("activity", "haemolysis"):
                pred = MacrelPredictor(runner, target)
                if cache_dir:
                    pred = CachedPredictor(pred, os.path.join(cache_dir, f"macrel_{target}.json"))
            else:
                raise ConfigError(
                    f"predictor {name!r} is not valid for target {target!r}; known names: {list(KNOWN_NAMES)}"
                )
            out[target].append(pred)
    return out
