"""Detectability: candidate signature fragments for mass-spectrometry detection.

We digest the peptide in silico with trypsin, keep fragments of useful length,
and check whether each fragment occurs in reference proteomes (human, livestock).
Fragments with no hit are *candidates* for detection; confirmation needs a lab.
"""
from __future__ import annotations

from typing import Dict, Iterable, List, Optional

from .features import validate

_IL = str.maketrans("I", "L")  # Ile and Leu are isobaric: mass spectrometry cannot tell them apart.


def tryptic_digest(seq: str, missed: int = 0) -> List[str]:
    """Cleave after K/R unless followed by P. ``missed`` allows missed cleavages."""
    s = validate(seq)
    cuts = [i + 1 for i in range(len(s) - 1) if s[i] in "KR" and s[i + 1] != "P"]
    bounds = [0] + cuts + [len(s)]
    pieces = [s[bounds[i]:bounds[i + 1]] for i in range(len(bounds) - 1)]
    out: List[str] = []
    for i in range(len(pieces)):
        for m in range(missed + 1):
            if i + m < len(pieces):
                out.append("".join(pieces[i:i + m + 1]))
    return out


def candidate_fragments(seq: str, min_len: int = 7, max_len: int = 20, missed: int = 0) -> List[str]:
    seen, out = set(), []
    for f in tryptic_digest(seq, missed):
        if min_len <= len(f) <= max_len and f not in seen:
            seen.add(f)
            out.append(f)
    return out


class ReferenceIndex:
    """All reference proteins joined by a delimiter, searched with substring search.

    Fast enough for a human-sized proteome on a laptop. ``treat_il_as_identical``
    collapses I to L on both sides because they are isobaric.
    """

    DELIM = "|"

    def __init__(self, sequences: Iterable[str], treat_il_as_identical: bool = True):
        self.treat_il = treat_il_as_identical
        seqs = [s.upper() for s in sequences]
        self.n_sequences = len(seqs)
        text = self.DELIM.join(seqs)
        self._text = text.translate(_IL) if self.treat_il else text

    def __bool__(self) -> bool:
        return self.n_sequences > 0

    def contains(self, fragment: str) -> bool:
        f = fragment.upper()
        return (f.translate(_IL) if self.treat_il else f) in self._text


def is_unique(fragment: str, reference_sequences: Iterable[str]) -> bool:
    """True if the fragment does not occur as an exact substring in any reference protein."""
    return not ReferenceIndex(reference_sequences, treat_il_as_identical=False).contains(fragment)


def assess(seq: str, settings: dict, reference: Optional[ReferenceIndex]) -> Dict[str, object]:
    """Fragments, which of them are unique, and a [0,1] detectability objective (None = NA)."""
    frags = candidate_fragments(
        seq, settings["fragment_min_len"], settings["fragment_max_len"], settings.get("missed_cleavages", 0)
    )
    checked = bool(reference)
    unique = [f for f in frags if not reference.contains(f)] if checked else []
    if not checked:
        score = None  # NA: no reference proteome, so uniqueness is unknown and the objective is excluded
    else:
        need = max(1, int(settings.get("required_unique_fragments", 2)))
        score = min(1.0, len(unique) / need)  # two unique fragments allow two independent MS targets [J]
    return {
        "fragments": frags,
        "unique_fragments": unique,
        "uniqueness_checked": checked,
        "score": score,
    }
