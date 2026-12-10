"""Independent cross-checks and the honest tool-status table.

Manual 10.2 asks for charge, GRAVY and moment to be cross-checked against Biopython or modlAMP
with documented tolerances. Cross-check values are shown in the report as a second opinion;
they never feed the ranking, so results stay identical whether or not these tools are installed.
"""
from __future__ import annotations

import importlib
import shutil
from typing import Dict, List, Optional, Sequence

from . import features

# Stated tolerances. Charge: PepScout uses a crude rule (K,R +1; H +0.1; D,E -1, no termini);
# modlAMP uses pKa values at the chosen pH, so small differences are expected.
CHARGE_TOLERANCE = 1.0
MW_TOLERANCE_DA = 1.0


def _version(mod: str) -> Optional[str]:
    try:
        m = importlib.import_module(mod)
    except Exception:  # noqa: BLE001 - any import failure means "not available"
        return None
    return str(getattr(m, "__version__", "installed"))


def modlamp_descriptors(sequences: Sequence[str]) -> Optional[Dict[str, dict]]:
    """modlAMP values for each sequence, or None when modlAMP is not installed or fails."""
    if _version("modlamp") is None or not sequences:
        return None
    try:
        from modlamp.descriptors import GlobalDescriptor
        uniq = list(dict.fromkeys(sequences))
        g = GlobalDescriptor(uniq)
        cols = {}
        g.calculate_charge(ph=7.0, amide=False)
        cols["charge_ph7"] = g.descriptor.flatten().tolist()
        g.calculate_MW(amide=False)
        cols["mw_da"] = g.descriptor.flatten().tolist()
        g.isoelectric_point(amide=False)
        cols["pi"] = g.descriptor.flatten().tolist()
        g.boman_index()
        cols["boman"] = g.descriptor.flatten().tolist()
        g.instability_index()
        cols["instability"] = g.descriptor.flatten().tolist()
        g.aliphatic_index()
        cols["aliphatic"] = g.descriptor.flatten().tolist()
        return {s: {k: float(v[i]) for k, v in cols.items()} for i, s in enumerate(uniq)}
    except Exception:  # noqa: BLE001
        return None


def charge_mass_agreement(rows: Sequence[dict], ref: Dict[str, dict]) -> dict:
    """How closely PepScout's charge and mass match the independent tool, over the screened rows."""
    dq, dm = [], []
    for r in rows:
        x = ref.get(r["sequence"])
        if x:
            dq.append(abs(r["charge"] - x["charge_ph7"]))
            dm.append(abs(r["mass_da"] - x["mw_da"]))
    if not dq:
        return {}
    return {
        "n": len(dq), "max_charge_diff": round(max(dq), 2), "mean_charge_diff": round(sum(dq) / len(dq), 2),
        "max_mass_diff_da": round(max(dm), 2),
        "within_charge_tolerance": sum(1 for d in dq if d <= CHARGE_TOLERANCE),
        "within_mass_tolerance": sum(1 for d in dm if d <= MW_TOLERANCE_DA),
        "charge_tolerance": CHARGE_TOLERANCE, "mass_tolerance_da": MW_TOLERANCE_DA,
    }


def tool_status() -> List[dict]:
    """One honest row per tool named in the manual: what it is, whether it is wired in, and why."""
    macrel_bin = shutil.which("macrel")
    rows = [
        {"tool": "PepScout core descriptors", "role": "length, charge, hydrophobicity, moment, mass", "status": "integrated",
         "detail": "built in; pure Python; unit-tested against manual values"},
        {"tool": "Macrel", "role": "activity (AMP) and haemolysis predictions", "version": "1.6.1 (verified)",
         "status": "integrated" if macrel_bin else "optional: not installed here",
         "detail": "wrapped as a predictor; install with pip install 'pepscout[macrel]'; failures never stop a run"},
        {"tool": "modlAMP", "role": "independent charge/mass check; pI, Boman index, instability, aliphatic index (BSD-3)",
         "version": _version("modlamp") or "-", "status": "integrated" if _version("modlamp") else "optional: not installed here",
         "detail": "cross-check only; never changes the ranking"},
        {"tool": "Biopython ProtParam", "role": "GRAVY and mass cross-check used in the test suite", "version": _version("Bio") or "-",
         "status": "test-time cross-check" if _version("Bio") else "optional: not installed here",
         "detail": "see tests/test_features.py"},
        {"tool": "AMPidentifier", "role": "ensemble AMP classifier (MIT licence)", "status": "not wired in",
         "detail": "pip-installable but pulls xgboost, lightgbm and ~70 MB of models; its command-line output has not been "
                   "verified here, so no wrapper is shipped rather than an unverified one"},
        {"tool": "PyAMPA", "role": "proteome screening, property prediction", "status": "not integrated",
         "detail": "not published on PyPI; manual lists it as a landscape tool, not a dependency"},
        {"tool": "AMPSeek (AMPlify, tAMPer, ColabFold)", "role": "activity + toxicity + structure workflow", "status": "not integrated",
         "detail": "needs Nextflow and Docker/Singularity: too heavy for a student laptop or a free web host"},
        {"tool": "PeptideCutter (ExPASy)", "role": "protease-site cross-check", "status": "manual check pending",
         "detail": "web tool; manual 10.3 asks for a hand cross-check of a sample, recorded in docs/VALIDATION.md"},
        {"tool": "Structure prediction / docking", "role": "3D hypotheses", "status": "out of scope",
         "detail": "manual 4.2: optional and 'hypothesis only'; short peptides are unreliable"},
    ]
    return rows
