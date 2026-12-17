"""Design-for-production score and a simple cost model.

All thresholds are judgement calls [J] living in the config (see citations). Claim allowed: "design-for-production score". Not allowed: "will be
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


def processing_motifs(prod: dict) -> list:
    """Regexes to avoid inside the peptide: extra motifs plus the selected processing protease's."""
    chosen = (prod.get("processing_motifs") or {}).get(prod.get("processing_protease", "sumo"), [])
    return list(prod.get("forbidden_motifs") or []) + list(chosen or [])


def needs_oxidative_folding(seq: str, cyclic: bool) -> bool:
    """Cyclic peptides with two or more cysteines need disulfide formation (a production flag, not a score)."""
    return bool(cyclic) and seq.count("C") >= 2


def cost_scenarios(mw_pep: float, carrier_mw: float, titres, recoveries, doses, days: float) -> list:
    """Every combination of titre, recovery and dose: culture litres per course. A table, never one number."""
    rows = []
    for t in titres:
        for r in recoveries:
            for d in doses:
                rows.append({"titre_g_per_l": t, "recovery": r, "dose_mg_day": d,
                             "litres_per_course": litres_per_course(mw_pep, carrier_mw, t, r, d, days)})
    return rows


def assess(seq: str, cfg, cyclic: bool = False) -> Dict[str, object]:
    """Sub-scores in [0,1], their weighted mean, and litres of culture per course.

    Cyclic peptides: the cysteine penalty is replaced by the oxidative-folding flag.
    Every peptide: its first residue after the cleavage site must not be proline.
    """
    s = validate(seq)
    prod = cfg["producibility"]
    fusion = cfg["fusion"]
    dosing = cfg["dosing"]
    mw = molecular_weight(s)
    motif = motif_score(s, processing_motifs(prod))
    if prod.get("no_proline_after_cleavage", True) and s.startswith("P"):
        motif = 0.0
    sub = {
        "length": length_score(len(s), prod["length"]),
        "cysteines": 1.0 if cyclic else cysteine_score(s, prod["cysteine_penalty"]),
        "hydrophobicity": hydrophobicity_score(hydrophobic_fraction(s), prod["hydrophobic_fraction"]),
        "motifs": motif,
        "fusion": fusion_efficiency(mw, fusion["carrier_mw_da"]),
    }
    w = prod["weights"]
    total_w = sum(w[k] for k in sub)
    score = sum(w[k] * v for k, v in sub.items()) / total_w
    return {
        "score": score,
        "sub": sub,
        "oxidative_folding": needs_oxidative_folding(s, cyclic),
        "litres_per_course": litres_per_course(
            mw, fusion["carrier_mw_da"], fusion["titre_g_per_l"], fusion["recovery"],
            dosing["dose_mg_day"], dosing["days"],
        ),
    }
