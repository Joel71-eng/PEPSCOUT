"""Gut-liability map: simplified protease cut-site rules.

This is a CRUDE PROXY. Never call it "stability". Cross-check a sample against
the PeptideCutter web tool by hand and record the agreement (docs/VALIDATION.md).

Rules are data, not code: they are loaded from ``configs/protease_rules.yaml``
so the science lead can add elastase, pepsin etc. without touching Python.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List

import yaml

from .features import validate

# Mirrors configs/protease_rules.yaml (a test enforces that they stay equal).
DEFAULT_RULES: Dict[str, dict] = {
    "trypsin": {
        "after": frozenset("KR"),
        "blocked_by_next": frozenset("P"),
        "citation": "Trypsin cuts after K/R (manual 2.5 [S]); proline block is a simplification [K].",
    },
    "chymotrypsin": {
        "after": frozenset("FY"),
        "blocked_by_next": frozenset("P"),
        "citation": "Chymotrypsin cuts after F/Y (manual 2.5 [S]); proline block is a simplification [K].",
    },
}


class RuleError(ValueError):
    """Raised when a rule file is malformed or a rule has no citation."""


def load_rules(path) -> Dict[str, dict]:
    with open(Path(path), encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    enzymes = data.get("enzymes")
    if not isinstance(enzymes, dict) or not enzymes:
        raise RuleError(f"{path}: expected a non-empty 'enzymes' mapping")
    rules: Dict[str, dict] = {}
    for name, spec in enzymes.items():
        if not isinstance(spec, dict):
            raise RuleError(f"{path}: enzyme {name!r} must be a mapping")
        citation = str(spec.get("citation") or "").strip()
        if not citation:
            raise RuleError(f"{path}: enzyme {name!r} has no citation; refusing to load")
        after = frozenset(str(x).upper() for x in spec.get("after") or [])
        if not after:
            raise RuleError(f"{path}: enzyme {name!r} has an empty 'after' list")
        rules[name] = {
            "after": after,
            "blocked_by_next": frozenset(str(x).upper() for x in spec.get("blocked_by_next") or []),
            "citation": citation,
        }
    return rules


def with_chymotrypsin_w(rules: Dict[str, dict]) -> Dict[str, dict]:
    """Copy of ``rules`` where chymotrypsin also cuts after W (the manual's starter-code simplification)."""
    out = {k: dict(v) for k, v in rules.items()}
    if "chymotrypsin" in out:
        out["chymotrypsin"]["after"] = frozenset(out["chymotrypsin"]["after"]) | {"W"}
    return out


def without_chymotrypsin_w(rules: Dict[str, dict]) -> Dict[str, dict]:
    """Copy of ``rules`` where chymotrypsin does not cut after W (the sourced F/Y rule)."""
    out = {k: dict(v) for k, v in rules.items()}
    if "chymotrypsin" in out:
        out["chymotrypsin"]["after"] = frozenset(out["chymotrypsin"]["after"]) - {"W"}
    return out


def cut_sites(seq: str, enzyme: str, rules: Dict[str, dict] = None) -> List[int]:
    """0-based indices i meaning: the bond between residue i and i+1 is predicted cleavable."""
    rules = rules or DEFAULT_RULES
    s = validate(seq)
    rule = rules[enzyme]
    return [
        i for i in range(len(s) - 1)
        if s[i] in rule["after"] and s[i + 1] not in rule["blocked_by_next"]
    ]


def liability_score(seq: str, rules: Dict[str, dict] = None) -> float:
    """Cut sites per residue, summed over enzymes (lower = fewer sites by this crude rule)."""
    rules = rules or DEFAULT_RULES
    s = validate(seq)
    return sum(len(cut_sites(s, e, rules)) for e in rules) / len(s)


def liability_map(seq: str, rules: Dict[str, dict] = None) -> str:
    """Per-position string, e.g. ``..T..C...``.

    Position i describes the bond after residue i. ``.`` = no predicted cut;
    the enzyme's initial (T, C, ...) = one enzyme cuts; ``*`` = more than one.
    """
    rules = rules or DEFAULT_RULES
    s = validate(seq)
    marks = ["."] * len(s)
    for enzyme in rules:
        letter = enzyme[0].upper()
        for i in cut_sites(s, enzyme, rules):
            marks[i] = letter if marks[i] == "." else "*"
    return "".join(marks)
