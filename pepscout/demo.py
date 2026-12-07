"""SYNTHETIC demo data, for testing the pipeline only.

!!! Nothing here is real. The sequences are random, the MICs come from an
invented rule plus noise, and any benchmark number computed from them is
MEANINGLESS as science. It exists so the cleaning, split and benchmark code
can be run and tested end to end without private or licensed data.
"""
from __future__ import annotations

import csv
import math
import random

from .features import hydrophobic_fraction, molecular_weight, net_charge, ug_per_ml_to_um

SYNTHETIC_SOURCE = "SYNTHETIC"
# Residue pool weights, loosely cationic-amphipathic so some peptides land in "active" territory.
_POOL = "KKKKRRLLLLAAAFFIIVVGGSWTNDEQHYMP"
_COLUMNS = ["sequence", "organism", "strain", "mic_value", "unit", "assay_medium", "reference",
            "source_db", "retrieval_date", "licence", "modifications", "cyclic"]


def _random_seq(rng: random.Random, n: int) -> str:
    return "".join(rng.choice(_POOL) for _ in range(n))


def _mutate(rng: random.Random, seq: str, n_subs: int) -> str:
    chars = list(seq)
    for pos in rng.sample(range(len(chars)), k=min(n_subs, len(chars))):
        chars[pos] = rng.choice(_POOL)
    return "".join(chars)


def _invented_mic_ug_ml(rng: random.Random, seq: str) -> float:
    """Invented rule: more charge and mid-range hydrophobicity -> lower MIC, plus noise."""
    z = 0.8 * (net_charge(seq) - 3.0) - 10.0 * abs(hydrophobic_fraction(seq) - 0.42) + rng.gauss(0, 1.0)
    log2_mic = max(0.0, min(8.0, 5.5 - z))
    return float(2 ** round(log2_mic))


def make_synthetic_raw(path, n_families: int = 70, seed: int = 42) -> int:
    """Write a raw MIC table in the format ``dataprep`` expects. Returns the number of rows."""
    rng = random.Random(seed)
    rows = []
    for fam in range(n_families):
        template = _random_seq(rng, rng.randint(12, 30))
        for _ in range(rng.randint(2, 5)):
            seq = _mutate(rng, template, rng.randint(0, 2))
            for organism in ("Klebsiella pneumoniae", "Escherichia coli"):
                if rng.random() > 0.8:
                    continue
                for _rep in range(rng.choice([1, 1, 2])):
                    mic = _invented_mic_ug_ml(rng, seq)
                    value = f">{int(mic)}" if mic >= 128 else str(int(mic))
                    rows.append({
                        "sequence": seq, "organism": organism, "strain": "synthetic", "mic_value": value,
                        "unit": "ug/mL", "assay_medium": "synthetic", "reference": f"synthetic-family-{fam}",
                        "source_db": SYNTHETIC_SOURCE, "retrieval_date": "synthetic", "licence": "none (synthetic)",
                        "modifications": "", "cyclic": "no",
                    })
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return len(rows)
