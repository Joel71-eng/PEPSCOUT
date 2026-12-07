"""Wrapper for an external open tool: Macrel (command line).

STATUS: verified against a real Macrel 1.6.1 install on 2026-12-06 (see
docs/VALIDATION.md). Two facts from that check matter:

* By default Macrel DROPS every peptide it classes as non-AMP from its output
  table. We therefore always pass ``--keep-negatives``; without it, most real
  batches would have missing rows.
* The ``Access`` identifiers are "arbitrarily assigned by Macrel" (its README),
  so results are matched on the ``Sequence`` column, never on the identifier.

Macrel's licence still has to be checked by the team before redistribution. Re-run
tests/test_predictors.py (the live test is skipped when Macrel is absent) after
upgrading Macrel. Do not scrape web servers or bypass usage terms.
"""
from __future__ import annotations

import glob
import gzip
import os
import re
import shutil
import subprocess
import tempfile
from typing import Dict, Iterable, List, Optional, Tuple

from .base import ExternalToolError, Predictor


def parse_macrel_prediction(text: str) -> Dict[str, Dict[str, float]]:
    """Parse a Macrel prediction table: {sequence: {'amp': p, 'haemolytic': p}}.

    Lines starting with '#' are comments. The first other line is the header;
    columns are looked up by name (Sequence, AMP_probability,
    Hemolytic_probability), so extra columns such as ``is_AMP`` are fine.
    """
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
    if len(lines) < 1:
        raise ExternalToolError("Macrel prediction file has no header")
    header = lines[0].split("\t")
    try:
        i_seq = header.index("Sequence")
        i_amp = header.index("AMP_probability")
        i_hem = header.index("Hemolytic_probability")
    except ValueError as exc:
        raise ExternalToolError(f"unexpected Macrel columns {header}; update the parser") from exc
    out: Dict[str, Dict[str, float]] = {}
    for ln in lines[1:]:
        parts = ln.split("\t")
        try:
            out[parts[i_seq].upper()] = {"amp": float(parts[i_amp]), "haemolytic": float(parts[i_hem])}
        except (IndexError, ValueError) as exc:
            raise ExternalToolError(f"cannot read Macrel row: {ln!r}") from exc
    return out


class MacrelRunner:
    """Runs Macrel once for a set of sequences and shares the result between predictors."""

    def __init__(self, command: str = "macrel", timeout: int = 900):
        self.command = command
        self.timeout = timeout
        self._results: Dict[str, Dict[str, float]] = {}
        self._version: Optional[str] = None

    def available(self) -> Tuple[bool, str]:
        if shutil.which(self.command):
            return True, ""
        return False, f"'{self.command}' not found on PATH; install Macrel and confirm its licence"

    def version(self) -> str:
        if self._version is None:
            self._version = "unknown"
            try:
                proc = subprocess.run([self.command, "--version"], capture_output=True, text=True, timeout=60)
                m = re.search(r"\d+(?:\.\d+)+", proc.stdout + proc.stderr)
                if m:
                    self._version = m.group(0)
            except (OSError, subprocess.SubprocessError):
                pass
        return self._version

    def run(self, sequences: Iterable[str]) -> None:
        todo = [s for s in dict.fromkeys(sequences) if s not in self._results]
        if not todo:
            return
        ok, reason = self.available()
        if not ok:
            raise ExternalToolError(reason)
        with tempfile.TemporaryDirectory() as tmp:
            fasta = os.path.join(tmp, "in.faa")
            with open(fasta, "w", encoding="utf-8") as fh:
                for i, s in enumerate(todo):
                    fh.write(f">s{i}\n{s}\n")
            outdir = os.path.join(tmp, "out")
            # --keep-negatives is essential: by default Macrel drops peptides it classes as non-AMP.
            cmd = [self.command, "peptides", "--fasta", fasta, "--output", outdir, "--keep-negatives", "--quiet"]
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=self.timeout)
            except (OSError, subprocess.SubprocessError) as exc:
                raise ExternalToolError(f"Macrel failed to run: {exc}") from exc
            if proc.returncode != 0:
                raise ExternalToolError(f"Macrel exited with {proc.returncode}: {proc.stderr.strip()[:300]}")
            files = sorted(glob.glob(os.path.join(outdir, "*prediction*")))
            if not files:
                raise ExternalToolError("Macrel produced no prediction file")
            opener = gzip.open if files[0].endswith(".gz") else open
            with opener(files[0], "rt", encoding="utf-8") as fh:
                table = parse_macrel_prediction(fh.read())
        missing = [s for s in todo if s not in table]
        if missing:
            raise ExternalToolError(
                f"Macrel returned no result for {len(missing)} of {len(todo)} sequence(s), e.g. {missing[0]!r}")
        for s in todo:
            self._results[s] = table[s]

    def value(self, seq: str, key: str) -> float:
        return self._results[seq][key]


class MacrelPredictor(Predictor):
    name = "macrel"
    kind = "external"

    def __init__(self, runner: MacrelRunner, target: str):
        if target not in ("activity", "haemolysis"):
            raise ValueError("Macrel provides activity and haemolysis only")
        self.runner = runner
        self.target = target
        self._key = "amp" if target == "activity" else "haemolytic"

    @property
    def version(self) -> str:  # type: ignore[override]
        return self.runner.version()

    def available(self) -> Tuple[bool, str]:
        return self.runner.available()

    def predict(self, sequences: Iterable[str]) -> Dict[str, float]:
        seqs: List[str] = list(sequences)
        self.runner.run(seqs)
        return {s: self.runner.value(s, self._key) for s in seqs}
