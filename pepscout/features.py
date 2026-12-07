"""Basic peptide descriptors. Pure Python, no dependencies.

Everything here is *computed* from the sequence string. None of it is a
prediction of activity. Differences from Biopython/modlAMP (e.g. pH-dependent
charge, termini) are documented in docs/VALIDATION.md.
"""
from __future__ import annotations

import math

# Kyte-Doolittle hydropathy scale.
KD = {
    "A": 1.8, "R": -4.5, "N": -3.5, "D": -3.5, "C": 2.5, "Q": -3.5, "E": -3.5,
    "G": -0.4, "H": -3.2, "I": 4.5, "L": 3.8, "K": -3.9, "M": 1.9, "F": 2.8,
    "P": -1.6, "S": -0.8, "T": -0.7, "W": -0.9, "Y": -1.3, "V": 4.2,
}
AMINO_ACIDS = frozenset(KD)
# Residues counted as "oil-loving" for the hydrophobic fraction (manual, Part 2.2).
HYDROPHOBIC = frozenset("AILMFVWC")

# Average residue masses (Da); peptide mass = sum of residues + one water.
MASS = {
    "G": 57.0519, "A": 71.0788, "S": 87.0782, "P": 97.1167, "V": 99.1326,
    "T": 101.1051, "C": 103.1388, "L": 113.1594, "I": 113.1594, "N": 114.1038,
    "D": 115.0886, "Q": 128.1307, "K": 128.1741, "E": 129.1155, "M": 131.1926,
    "H": 137.1411, "F": 147.1766, "R": 156.1875, "Y": 163.1760, "W": 186.2132,
}
WATER = 18.0153


def validate(seq: str) -> str:
    """Return the cleaned uppercase sequence or raise ValueError."""
    s = seq.strip().upper()
    if not s:
        raise ValueError("empty sequence")
    bad = sorted(set(s) - AMINO_ACIDS)
    if bad:
        raise ValueError(f"non-standard residues: {bad}")
    return s


def net_charge(seq: str) -> float:
    """Crude net charge at neutral pH: K,R = +1; H = +0.1; D,E = -1 (termini ignored)."""
    s = validate(seq)
    return s.count("K") + s.count("R") + 0.1 * s.count("H") - s.count("D") - s.count("E")


def gravy(seq: str) -> float:
    """Grand average of hydropathy (Kyte-Doolittle)."""
    s = validate(seq)
    return sum(KD[a] for a in s) / len(s)


def hydrophobic_fraction(seq: str) -> float:
    s = validate(seq)
    return sum(a in HYDROPHOBIC for a in s) / len(s)


def hydrophobic_moment(seq: str, angle_deg: float = 100.0) -> float:
    """Helical hydrophobic moment (Kyte-Doolittle), mean per residue.

    Each residue is a vector of length KD[a] rotated ``angle_deg`` per step
    (100 degrees for an alpha helix); the moment is the length of the sum.
    """
    s = validate(seq)
    sx = sum(KD[a] * math.cos(math.radians(angle_deg * i)) for i, a in enumerate(s))
    sy = sum(KD[a] * math.sin(math.radians(angle_deg * i)) for i, a in enumerate(s))
    return math.hypot(sx, sy) / len(s)


def molecular_weight(seq: str) -> float:
    """Average molecular weight in Da (linear peptide, free termini)."""
    s = validate(seq)
    return sum(MASS[a] for a in s) + WATER


def composition(seq: str) -> dict:
    """Fraction of each of the 20 amino acids, in alphabetical order."""
    s = validate(seq)
    return {a: s.count(a) / len(s) for a in sorted(AMINO_ACIDS)}


def describe(seq: str) -> dict:
    """Rounded descriptor summary used in exercises and reports."""
    s = validate(seq)
    return {
        "length": len(s),
        "charge": round(net_charge(s), 2),
        "gravy": round(gravy(s), 3),
        "hydrophobic_fraction": round(hydrophobic_fraction(s), 3),
        "moment": round(hydrophobic_moment(s), 3),
        "mass_da": round(molecular_weight(s), 1),
    }


def ug_per_ml_to_um(ug_per_ml: float, mw_da: float) -> float:
    """MIC conversion: ug/mL (= mg/L) -> micromolar. uM = (ug/mL) / MW(g/mol) * 1000."""
    return ug_per_ml / mw_da * 1000.0


def um_to_ug_per_ml(um: float, mw_da: float) -> float:
    return um * mw_da / 1000.0
