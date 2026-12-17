"""Reading user-supplied tables: peptide lists, labelled sets and raw MIC exports.

Design rules, same as the rest of PepScout: bad rows never crash a batch (they
become counted, explained issues), large files are capped with a clear message,
and nothing is stored beyond the temporary files of the current run.
"""
from __future__ import annotations

import csv
import io
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from .features import AMINO_ACIDS
from .seqio import Issue, ParseResult, Record, clean_sequence

MAX_BYTES = 60 * 1024 * 1024      # refuse files larger than this (web app guard)
MAX_ROWS = 100_000                # rows read from one table
SEQ_NAMES = ("sequence", "seq", "peptide", "peptide_sequence", "aa_sequence", "sequences")
ID_NAMES = ("id", "name", "peptide_id", "accession", "identifier", "dbaasp_id")
LABEL_NAMES = ("active", "label", "class", "activity", "is_amp", "amp", "y")
ORG_NAMES = ("organism", "target", "species", "target_organism", "bacterium")
_POS = {"1", "yes", "y", "true", "active", "amp", "positive", "pos", "+"}
_NEG = {"0", "no", "n", "false", "inactive", "non-amp", "non_amp", "negative", "neg", "-"}


class UploadError(ValueError):
    """A problem with an uploaded file that the user can act on; the message is shown as-is."""


@dataclass
class Table:
    columns: List[str]
    rows: List[Dict[str, str]]
    delimiter: str
    truncated: bool = False


@dataclass
class Sniff:
    kind: str  # peptides | labelled | raw_mic | fasta | unknown
    n_rows: int
    columns: List[str]
    seq_col: Optional[str] = None
    id_col: Optional[str] = None
    label_col: Optional[str] = None
    message: str = ""
    warnings: List[str] = field(default_factory=list)


def _read_bytes(path) -> str:
    p = Path(path)
    if not p.exists():
        raise UploadError("the uploaded file could not be found; please upload it again")
    if p.stat().st_size > MAX_BYTES:
        raise UploadError(f"file is {p.stat().st_size / 1e6:.0f} MB; the limit here is {MAX_BYTES // 2**20} MB. "
                          "Split it, or run PepScout locally (pip install) for very large files.")
    raw = p.read_bytes()
    if b"\x00" in raw[:4096]:
        raise UploadError("this looks like a binary file (for example .xlsx). Export it as CSV or TSV first.")
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise UploadError("could not decode the file as text")


def read_table(path) -> Table:
    """CSV/TSV/semicolon-separated table with a header row; delimiter auto-detected."""
    text = _read_bytes(path)
    head = text[:20000]
    try:
        delim = csv.Sniffer().sniff(head, delimiters=",\t;|").delimiter
    except csv.Error:
        delim = "\t" if head.count("\t") > head.count(",") else ","
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    try:
        header = next(reader)
    except StopIteration:
        raise UploadError("the file is empty")
    columns = [re.sub(r"\s+", "_", (h or "").strip().lower()) for h in header]
    rows: List[Dict[str, str]] = []
    truncated = False
    for rec in reader:
        if not any(c.strip() for c in rec):
            continue
        if len(rows) >= MAX_ROWS:
            truncated = True
            break
        rows.append({c: (rec[i].strip() if i < len(rec) else "") for i, c in enumerate(columns)})
    return Table(columns, rows, delim, truncated)


def _first(cols: Sequence[str], names: Sequence[str]) -> Optional[str]:
    return next((n for n in names if n in cols), None)


def sniff(path) -> Sniff:
    """Work out what an uploaded file is and say so in plain words."""
    text_head = _read_bytes(path)[:2000].lstrip()
    if text_head.startswith(">"):
        n = sum(1 for line in _read_bytes(path).splitlines() if line.startswith(">"))
        return Sniff("fasta", n, [], message=f"FASTA file with {n:,} sequence(s).")
    t = read_table(path)
    cols = t.columns
    seq, ident = _first(cols, SEQ_NAMES), _first(cols, ID_NAMES)
    label = _first(cols, LABEL_NAMES)
    s = Sniff("unknown", len(t.rows), cols, seq, ident, label)
    if t.truncated:
        s.warnings.append(f"only the first {MAX_ROWS:,} rows are read")
    if seq is None:
        s.message = ("No sequence column found. Name the column one of: " + ", ".join(SEQ_NAMES[:4])
                     + ". Columns seen: " + ", ".join(cols[:12]))
        return s
    if {"mic_value", "unit"} <= set(cols) and _first(cols, ORG_NAMES):
        s.kind = "raw_mic"
        s.message = f"Raw MIC table with {len(t.rows):,} rows (sequence, organism, mic_value, unit). Can be cleaned and labelled."
    elif label:
        s.kind = "labelled"
        s.message = f"Labelled set with {len(t.rows):,} rows (label column: '{label}'). Can train, check and suggest."
    else:
        s.kind = "peptides"
        s.message = f"Peptide list with {len(t.rows):,} rows. Can be screened."
    return s


def _label_value(raw: str) -> Optional[int]:
    v = (raw or "").strip().lower()
    if v in _POS:
        return 1
    if v in _NEG:
        return 0
    return None


def peptides_from_table(path, seq_col: Optional[str] = None, id_col: Optional[str] = None,
                        max_length: int = 100) -> ParseResult:
    """Turn a table (or a FASTA file) into records for screening; every dropped row is explained."""
    head = _read_bytes(path)[:2000].lstrip()
    if head.startswith(">"):
        from .seqio import read_file
        return read_file(path, max_length=max_length)
    t = read_table(path)
    seq_col = seq_col or _first(t.columns, SEQ_NAMES)
    if not seq_col or seq_col not in t.columns:
        raise UploadError("no sequence column found; name it 'sequence' (or peptide / seq)")
    id_col = id_col or _first(t.columns, ID_NAMES)
    org_col = _first(t.columns, ORG_NAMES)
    out = ParseResult()
    seen: Counter = Counter()
    for n, row in enumerate(t.rows, start=2):
        raw = row.get(seq_col, "")
        seq = clean_sequence(raw)
        pid = (row.get(id_col, "") if id_col else "") or f"row{n - 1}"
        if not seq:
            out.issues.append(Issue(n, pid, "empty sequence"))
            continue
        bad = sorted(set(seq) - AMINO_ACIDS)
        if bad:
            out.issues.append(Issue(n, pid, f"non-standard residue(s) {''.join(bad)}"))
            continue
        if len(seq) > max_length:
            out.issues.append(Issue(n, pid, f"longer than {max_length} residues"))
            continue
        seen[pid] += 1
        if seen[pid] > 1:
            pid = f"{pid}_{seen[pid]}"
        cyc = (row.get("cyclic", "") or "").strip().lower() in ("yes", "true", "1")
        out.records.append(Record(id=pid, sequence=seq, organism=(row.get(org_col, "") if org_col else ""),
                                  source=(row.get("source", "") or ""), cyclic=cyc,
                                  role=(row.get("role", "") or "").strip()))   # optional columns survive an upload
    if t.truncated:
        out.issues.append(Issue(0, "", f"only the first {MAX_ROWS:,} rows were read", "warning"))
    return out


def labelled_from_table(path, seq_col: Optional[str] = None, label_col: Optional[str] = None,
                        id_col: Optional[str] = None) -> Tuple[List[Tuple[str, str, int]], List[str]]:
    """(id, sequence, label) rows plus plain-language notes about dropped rows."""
    t = read_table(path)
    seq_col = seq_col or _first(t.columns, SEQ_NAMES)
    label_col = label_col or _first(t.columns, LABEL_NAMES)
    id_col = id_col or _first(t.columns, ID_NAMES)
    if not seq_col or not label_col:
        raise UploadError("need a sequence column and a label column (1/0, active/inactive, yes/no)")
    parsed: List[Tuple[str, str, int]] = []
    dropped: Counter = Counter()
    for n, r in enumerate(t.rows, start=1):
        seq = clean_sequence(r.get(seq_col, ""))
        y = _label_value(r.get(label_col, ""))
        if not seq or set(seq) - AMINO_ACIDS:
            dropped["empty or non-standard sequence"] += 1
        elif y is None:
            dropped["label not recognised (use 1/0, yes/no, active/inactive)"] += 1
        else:
            parsed.append(((r.get(id_col, "") if id_col else "") or f"row{n}", seq, y))
    labels_of: Dict[str, set] = {}
    for _, seq, y in parsed:
        labels_of.setdefault(seq, set()).add(y)
    rows: List[Tuple[str, str, int]] = []
    kept = set()
    for pid, seq, y in parsed:
        if len(labels_of[seq]) > 1:  # contradictory labels: unreliable, drop every copy
            dropped["same sequence with conflicting labels"] += 1
        elif seq in kept:
            dropped["exact duplicate"] += 1
        else:
            kept.add(seq)
            rows.append((pid, seq, y))
    notes = [f"{v:,} row(s) dropped: {k}" for k, v in sorted(dropped.items())]
    return rows, notes


def heldout_actives(rows, cfg, n: int, seed: int = 42):
    """Positive controls taken from the DATA, not from memory: up to ``n`` known actives from the held-out
    side of a cluster split (so they are not close relatives of the training peptides).

    ``rows`` are (id, sequence, label) with label 1 = MIC at or below the cut-off. Returns Record objects with
    role ``positive_control`` and a source line carrying the database accession (the id).
    """
    from .seqio import Record
    from .split import cluster_by_kmers, group_split
    if n <= 0 or not rows:
        return []
    seqs = {i: s for i, s, _ in rows}
    clusters = cluster_by_kmers(seqs, cfg["ranking"]["cluster"]["k"], cfg["ranking"]["cluster"]["threshold"])
    _, test = group_split(clusters, cfg["benchmark"]["test_fraction"], seed)
    label = {i: y for i, _, y in rows}
    picked, seen = [], set()
    for i in sorted(i for i in test if label[i] == 1):   # one control per distinct sequence (strain records repeat a peptide)
        if seqs[i] not in seen:
            seen.add(seqs[i])
            picked.append(i)
    ids = picked[:n]
    return [Record(id=f"pos_{i}", sequence=seqs[i], role="positive_control",
                   source=f"held-out active from the data (accession {i}); MIC at or below {cfg['label_cutoff_um']} uM")
            for i in ids]


def summarize_labels(rows: Sequence[Tuple[str, str, int]]) -> Dict[str, int]:
    n1 = sum(1 for _, _, y in rows if y == 1)
    return {"active": n1, "inactive": len(rows) - n1}


def write_synthetic_labelled_csv(path, n: int = 400, seed: int = 7) -> Path:
    """A SYNTHETIC labelled set for trying the app. Labels follow a made-up rule (a mix of charge and
    hydrophobic fraction = 'active') plus 10 % label noise. It says nothing about real peptides."""
    import random

    from .features import describe
    rng = random.Random(seed)
    letters = sorted(AMINO_ACIDS)
    out = Path(path)
    with open(out, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["id", "sequence", "active", "source"])
        for i in range(n):
            pool = "KRLLIVFAGSTW" if i % 2 else "".join(letters)
            seq = "".join(rng.choice(pool) for _ in range(rng.randint(12, 28)))
            d = describe(seq)
            y = int(d["charge"] / 2 + 6 * d["hydrophobic_fraction"] >= 4.6)
            if rng.random() < 0.1:
                y = 1 - y
            w.writerow([f"syn{i:04d}", seq, y, "SYNTHETIC (generated by PepScout; not real data)"])
    return out
