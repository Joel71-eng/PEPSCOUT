"""Reading and validating peptide input (pasted text, CSV, FASTA).

Named ``seqio`` rather than ``io`` so it can never shadow the standard library
when a script is run from inside the package directory.

Design rule: bad input never crashes the batch. Every problem becomes an
``Issue`` with a line number and the run carries on with the valid records.
"""
from __future__ import annotations

import csv
import io as _stdio
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set

from .features import AMINO_ACIDS

DEFAULT_MAX_LENGTH = 100
DEFAULT_MIN_LENGTH = 2
_TRUE = {"yes", "y", "true", "1", "cyclic"}


@dataclass(frozen=True)
class Record:
    id: str
    sequence: str
    source: str = ""
    organism: str = ""
    cyclic: bool = False
    role: str = ""


@dataclass(frozen=True)
class Issue:
    line: int
    id: str
    message: str
    level: str = "error"  # "error" (record rejected) or "warning"

    def __str__(self) -> str:
        who = f" [{self.id}]" if self.id else ""
        return f"line {self.line}{who}: {self.level}: {self.message}"


@dataclass
class ParseResult:
    records: List[Record] = field(default_factory=list)
    issues: List[Issue] = field(default_factory=list)

    @property
    def n_rejected(self) -> int:
        return sum(1 for i in self.issues if i.level == "error")


def clean_sequence(raw: str) -> str:
    """Strip whitespace and digits (pasted numbering) and uppercase."""
    return re.sub(r"[\s\d]", "", raw or "").upper()


class _Builder:
    """Shared validation for every input format."""

    def __init__(self, max_length: int, min_length: int):
        self.max_length = max_length
        self.min_length = min_length
        self.result = ParseResult()
        self._seen: Set[str] = set()
        self._auto = 0

    def next_auto_id(self) -> str:
        self._auto += 1
        return f"pep{self._auto:03d}"

    def add(self, line: int, rid: str, raw_seq: str, **meta) -> Optional[Record]:
        rid = (rid or "").strip() or self.next_auto_id()
        seq = clean_sequence(raw_seq)
        problem = None
        if not seq:
            problem = "empty sequence"
        else:
            bad = sorted(set(seq) - AMINO_ACIDS)
            if bad:
                problem = f"non-standard residues {bad}; only the 20 standard amino acids are accepted"
            elif len(seq) > self.max_length:
                problem = (
                    f"{len(seq)} residues; this tool is for peptides (maximum {self.max_length}), "
                    "not whole proteins"
                )
            elif len(seq) < self.min_length:
                problem = f"{len(seq)} residue(s); minimum is {self.min_length}"
        if problem is None and rid in self._seen:
            problem = "duplicate id"
        if problem:
            self.result.issues.append(Issue(line, rid, problem))
            return None
        self._seen.add(rid)
        rec = Record(id=rid, sequence=seq, **meta)
        self.result.records.append(rec)
        return rec


def _as_bool(value: str) -> bool:
    return (value or "").strip().lower() in _TRUE


def parse_fasta_text(text: str, max_length: int = DEFAULT_MAX_LENGTH,
                     min_length: int = DEFAULT_MIN_LENGTH) -> ParseResult:
    b = _Builder(max_length, min_length)
    cur_id: Optional[str] = None
    cur_line = 0
    chunks: List[str] = []

    def flush() -> None:
        if cur_id is not None:
            b.add(cur_line, cur_id, "".join(chunks))

    for n, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        if line.startswith(">"):
            flush()
            header = line[1:].strip()
            cur_id = header.split()[0] if header else ""
            cur_line, chunks = n, []
        elif cur_id is None:
            b.result.issues.append(Issue(n, "", "sequence line before any '>' header"))
        else:
            chunks.append(line)
    flush()
    return b.result


def parse_csv_text(text: str, max_length: int = DEFAULT_MAX_LENGTH,
                   min_length: int = DEFAULT_MIN_LENGTH) -> ParseResult:
    b = _Builder(max_length, min_length)
    reader = csv.DictReader(_stdio.StringIO(text))
    if reader.fieldnames is None:
        b.result.issues.append(Issue(1, "", "empty file"))
        return b.result
    reader.fieldnames = [(h or "").strip().lower() for h in reader.fieldnames]
    if "sequence" not in reader.fieldnames:
        b.result.issues.append(Issue(1, "", "CSV needs a 'sequence' column (optional: id, source, organism, cyclic, role)"))
        return b.result
    for row in reader:
        get = lambda k: (row.get(k) or "").strip()  # noqa: E731
        b.add(
            reader.line_num, get("id"), row.get("sequence") or "",
            source=get("source"), organism=get("organism"),
            cyclic=_as_bool(get("cyclic")), role=get("role"),
        )
    return b.result


def parse_plain_text(text: str, max_length: int = DEFAULT_MAX_LENGTH,
                     min_length: int = DEFAULT_MIN_LENGTH) -> ParseResult:
    """One peptide per line: either ``SEQUENCE`` or ``id,SEQUENCE`` (comma, tab or semicolon)."""
    b = _Builder(max_length, min_length)
    lines = text.splitlines()
    filled = [n for n, ln in enumerate(lines, start=1) if ln.strip()]
    first, last = (filled[0], filled[-1]) if filled else (0, 0)
    for n, line in enumerate(lines, start=1):
        if not line.strip():
            if first < n < last:  # leading and trailing blank lines are just paste noise
                b.result.issues.append(Issue(n, "", "empty line skipped", level="warning"))
            continue
        parts = re.split(r"[,\t;]", line, maxsplit=1)
        if len(parts) == 2:
            b.add(n, parts[0], parts[1])
        else:
            b.add(n, "", parts[0])
    return b.result


def parse_text(text: str, max_length: int = DEFAULT_MAX_LENGTH,
               min_length: int = DEFAULT_MIN_LENGTH, fmt: str = "auto") -> ParseResult:
    """Parse pasted text, CSV or FASTA. ``fmt`` is auto, fasta, csv or text."""
    text = text.lstrip("﻿")  # Excel adds a BOM to UTF-8 CSV files
    if fmt == "auto":
        stripped = text.lstrip()
        first = stripped.splitlines()[0].lower() if stripped else ""
        if stripped.startswith(">"):
            fmt = "fasta"
        elif "," in first and "sequence" in first:
            fmt = "csv"
        else:
            fmt = "text"
    parsers = {"fasta": parse_fasta_text, "csv": parse_csv_text, "text": parse_plain_text}
    if fmt not in parsers:
        raise ValueError(f"unknown format {fmt!r}")
    return parsers[fmt](text, max_length, min_length)


def read_file(path, max_length: int = DEFAULT_MAX_LENGTH,
              min_length: int = DEFAULT_MIN_LENGTH) -> ParseResult:
    p = Path(path)
    text = p.read_text(encoding="utf-8-sig", errors="replace")
    ext = p.suffix.lower()
    fmt = {".fasta": "fasta", ".fa": "fasta", ".faa": "fasta", ".csv": "csv"}.get(ext, "auto")
    return parse_text(text, max_length, min_length, fmt)


def read_fasta_sequences(path) -> Dict[str, str]:
    """Load a FASTA file of any size/content (used for reference proteomes).

    No peptide validation is applied: proteins may be long and contain X, U etc.
    """
    seqs: Dict[str, str] = {}
    cur, buf = None, []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if line.startswith(">"):
                if cur is not None:
                    seqs[cur] = "".join(buf).upper()
                cur, buf = (line[1:].split() or [f"seq{len(seqs) + 1}"])[0], []
            elif cur is not None and line:
                buf.append(line)
    if cur is not None:
        seqs[cur] = "".join(buf).upper()
    return seqs


def write_fasta(records, path) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for r in records:
            fh.write(f">{r.id}\n{r.sequence}\n")
