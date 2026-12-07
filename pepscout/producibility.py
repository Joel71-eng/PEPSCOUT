"""Design-for-production score and a simple cost model.

All thresholds are PROPOSALS [J] living in the config for the science lead to
confirm. Claim allowed: "design-for-production score". Not allowed: "will be
cheap to make".
"""
from __future__ import annotations

import re
from typing import Dict, Optional

from .features import hydrophobic_fraction, molecular_weight, validate


def _clip01(x: float) -> float:
    return max(0.0, min(1.0, x))


def length_score(n: int, p: dict) -> float:
    """1.0 between full_min and full_max, falling linearly to 0 at zero_below / zero_above."""
    if p["full_min"] <= n <= p["full_max"]:
        return 1.0
    if n <= p["zero_below"] or n >= p["zero_above"]:
        return 0.0
    if n < p["full_min"]:
        return (n - p["zero_below"]) / (p["full_min"] - p["zero_below"])
    return (p["zero_above"] - n) / (p["zero_above"] - p["full_max"])


def cysteine_score(seq: str, penalty: float) -> float:
    return _clip01(1.0 - penalty * seq.count("C"))


def hydrophobicity_score(frac: float, p: dict) -> float:
    if frac <= p["full_max"]:
        return 1.0
    if frac >= p["zero_at"]:
        return 0.0
    return (p["zero_at"] - frac) / (p["zero_at"] - p["full_max"])


def motif_score(seq: str, motifs) -> float:
    """0 if any configured cleavage-site motif (a regex) occurs inside the peptide, else 1."""
    return 0.0 if any(re.search(m, seq) for m in motifs or []) else 1.0


def fusion_efficiency(mw_pep: float, mw_carrier: float) -> float:
    """Share of the fusion's mass that is peptide."""
    return mw_pep / (mw_pep + mw_carrier)


def litres_per_course(mw_pep: float, mw_carrier: float, titre_g_per_l: float,
                      recovery: float, dose_mg_day: float, days: float) -> Optional[float]:
    """Culture volume needed for one treatment course (assumption-driven, see config)."""
    fraction = mw_pep / (mw_pep + mw_carrier)
    pep_mg_per_l = fraction * titre_g_per_l * 1000.0 * recovery
    if pep_mg_per_l <= 0:
        return None
    return dose_mg_day * days / pep_mg_per_l


def assess(seq: str, cfg) -> Dict[str, object]:
    """Sub-scores in [0,1], their weighted mean, and litres of culture per course."""
    s = validate(seq)
    prod = cfg["producibility"]
    fusion = cfg["fusion"]
    dosing = cfg["dosing"]
    mw = molecular_weight(s)
    sub = {
        "length": length_score(len(s), prod["length"]),
        "cysteines": cysteine_score(s, prod["cysteine_penalty"]),
        "hydrophobicity": hydrophobicity_score(hydrophobic_fraction(s), prod["hydrophobic_fraction"]),
        "motifs": motif_score(s, prod.get("forbidden_motifs")),
        "fusion": fusion_efficiency(mw, fusion["carrier_mw_da"]),
    }
    w = prod["weights"]
    total_w = sum(w[k] for k in sub)
    score = sum(w[k] * v for k, v in sub.items()) / total_w
    return {
        "score": score,
        "sub": sub,
        "litres_per_course": litres_per_course(
            mw, fusion["carrier_mw_da"], fusion["titre_g_per_l"], fusion["recovery"],
            dosing["dose_mg_day"], dosing["days"],
        ),
    }
