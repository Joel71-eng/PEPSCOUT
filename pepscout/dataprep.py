"""Cleaning of raw public MIC data into ``peptides_clean.csv`` and ``labels.csv``.

Rules (manual Part 9.2), each counted in ``cleaning_report.json``:

1. Uppercase; reject sequences with letters outside the 20 standard amino acids.
2. Keep linear, ribosomal, unmodified L-amino-acid peptides only.
3. Convert every MIC to micromolar using molecular weight. Ranges are dropped.
   One-sided values (">64", "<2") are kept only when they are unambiguous for
   the chosen label cut-off; otherwise they are dropped. Nothing is guessed.
4. Duplicate (sequence, organism) measurements become one row: the geometric
   mean of exact values, with the count kept.
5. Source database, retrieval date and licence are carried through. Check each
   database's terms before committing or sharing its data.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from collections import Counter, OrderedDict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .config import Config, sha256_file
from .features import AMINO_ACIDS, molecular_weight, ug_per_ml_to_um
from .seqio import clean_sequence

CLEAN_COLUMNS = ["id", "sequence", "organism", "strain", "mic_um", "qualifier", "n_measurements",
                 "assay_medium", "reference", "source_db", "retrieval_date", "licence"]
LABEL_COLUMNS = ["id", "panel", "active", "cutoff_um"]
_NONE = {"", "none", "no", "n/a", "na", "-", "unmodified"}
_MIC_RE = re.compile(r"^\s*(>=|<=|>|<|≥|≤|=)?\s*(\d+(?:\.\d+)?)\s*$")
_QUAL = {">=": ">", "≥": ">", ">": ">", "<=": "<", "≤": "<", "<": "<", "=": "", None: ""}
_MASS_UNITS = {"ug/ml": 1.0, "µg/ml": 1.0, "μg/ml": 1.0, "mg/l": 1.0, "ug/l": 0.001, "mg/ml": 1000.0}
_MOLAR_UNITS = {"um": 1.0, "µm": 1.0, "μm": 1.0, "nm": 0.001, "mm": 1000.0}


class DataPrepError(ValueError):
    """Raised for unusable input (missing columns, no organism_match in the config)."""


def parse_mic(text: str) -> Optional[Tuple[str, float]]:
    """('' | '>' | '<', value) for one number, or None for ranges, blanks and text."""
    m = _MIC_RE.match((text or "").replace(",", "."))
    if not m:
        return None
    return _QUAL[m.group(1)], float(m.group(2))


def to_um(value: float, unit: str, sequence: str) -> Optional[float]:
    u = (unit or "").strip().lower().replace(" ", "")
    if u in _MOLAR_UNITS:
        return value * _MOLAR_UNITS[u]
    if u in _MASS_UNITS:
        return ug_per_ml_to_um(value * _MASS_UNITS[u], molecular_weight(sequence))
    return None


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())[:12] or "org"


def _geomean(values: List[float]) -> float:
    return math.exp(sum(math.log(v) for v in values) / len(values))


def _join_unique(values) -> str:
    return "; ".join(OrderedDict.fromkeys(v for v in values if v))


def clean_raw(raw_csv, cfg: Config, out_dir) -> dict:
    """Clean ``raw_csv`` and write peptides_clean.csv, labels.csv and cleaning_report.json to out_dir."""
    if not cfg["organism_match"]:
        raise DataPrepError("the config has no organism_match; labels need at least one organism name")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with open(raw_csv, encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        reader.fieldnames = [(h or "").strip().lower() for h in reader.fieldnames or []]
        missing = {"sequence", "organism", "mic_value", "unit"} - set(reader.fieldnames)
        if missing:
            raise DataPrepError(f"raw CSV is missing required columns: {sorted(missing)}")
        raw_rows = list(reader)

    drops: Counter = Counter()
    groups: "OrderedDict[Tuple[str, str], List[dict]]" = OrderedDict()
    for row in raw_rows:
        get = lambda k: (row.get(k) or "").strip()  # noqa: E731
        seq = clean_sequence(get("sequence"))
        if not seq or set(seq) - AMINO_ACIDS:
            drops["non_standard_or_empty_sequence"] += 1
            continue
        if get("modifications").lower() not in _NONE or get("cyclic").lower() in ("yes", "true", "1"):
            drops["modified_or_cyclic"] += 1
            continue
        mic = parse_mic(get("mic_value"))
        if mic is None:
            drops["mic_range_or_unreadable"] += 1
            continue
        um = to_um(mic[1], get("unit"), seq)
        if um is None or um <= 0:
            drops["unknown_unit_or_non_positive"] += 1
            continue
        org = re.sub(r"\s+", " ", get("organism")).strip()
        if not org:
            drops["missing_organism"] += 1
            continue
        groups.setdefault((seq, org.lower()), []).append({**{k: get(k) for k in (
            "strain", "assay_medium", "reference", "source_db", "retrieval_date", "licence")},
            "organism": org, "qualifier": mic[0], "um": um})

    clean_rows: List[dict] = []
    id_owner: Dict[str, str] = {}
    for (seq, org_key), items in groups.items():
        exact = [i["um"] for i in items if i["qualifier"] == ""]
        if exact:
            um, qualifier, n = _geomean(exact), "", len(exact)
        else:
            gts = [i["um"] for i in items if i["qualifier"] == ">"]
            lts = [i["um"] for i in items if i["qualifier"] == "<"]
            if gts and lts:
                drops["conflicting_one_sided_values"] += 1
                continue
            um, qualifier, n = (max(gts), ">", len(gts)) if gts else (min(lts), "<", len(lts))
        digest = hashlib.sha1(seq.encode()).hexdigest()[:8]
        row_id = f"{digest}_{_slug(org_key)}"
        if id_owner.setdefault(row_id, org_key) != org_key:
            # the slug is shortened, so two strains of one peptide can share it: keep every id unique
            row_id = f"{row_id}_{hashlib.sha1(org_key.encode()).hexdigest()[:4]}"
            id_owner[row_id] = org_key
        clean_rows.append({
            "id": row_id, "sequence": seq, "organism": items[0]["organism"],
            "strain": _join_unique(i["strain"] for i in items), "mic_um": round(um, 4),
            "qualifier": qualifier, "n_measurements": n,
            "assay_medium": _join_unique(i["assay_medium"] for i in items),
            "reference": _join_unique(i["reference"] for i in items),
            "source_db": _join_unique(i["source_db"] for i in items),
            "retrieval_date": _join_unique(i["retrieval_date"] for i in items),
            "licence": _join_unique(i["licence"] for i in items),
        })

    cutoff = cfg["label_cutoff_um"]
    match = [m.lower() for m in cfg["organism_match"]]
    labels: List[dict] = []
    ambiguous = 0
    for r in clean_rows:
        if not any(m in r["organism"].lower() for m in match):
            continue
        q, um = r["qualifier"], r["mic_um"]
        if q == "":
            active = int(um <= cutoff)
        elif q == ">" and um >= cutoff:
            active = 0          # MIC > value >= cutoff, so certainly inactive at this cut-off
        elif q == "<" and um <= cutoff:
            active = 1          # MIC < value <= cutoff, so certainly active at this cut-off
        else:
            ambiguous += 1      # one-sided value that does not settle the label: not guessed
            continue
        labels.append({"id": r["id"], "panel": cfg["panel"], "active": active, "cutoff_um": cutoff})

    _write(out / "peptides_clean.csv", CLEAN_COLUMNS, clean_rows)
    _write(out / "labels.csv", LABEL_COLUMNS, labels)
    report = {
        "input_file": Path(raw_csv).name, "input_sha256": sha256_file(raw_csv), "panel": cfg["panel"],
        "label_cutoff_um": cutoff, "config_hash": cfg.hash,
        "rows_in": len(raw_rows), "rows_dropped": dict(sorted(drops.items())),
        "ambiguous_one_sided_not_labelled": ambiguous,
        "clean_rows": len(clean_rows), "labelled_rows": len(labels),
        "active": sum(l["active"] for l in labels), "inactive": sum(1 - l["active"] for l in labels),
        "organisms": dict(Counter(r["organism"] for r in clean_rows)),
        "source_dbs": sorted({s for r in clean_rows for s in r["source_db"].split("; ") if s}),
        "retrieval_dates": sorted({s for r in clean_rows for s in r["retrieval_date"].split("; ") if s}),
        "licences": sorted({s for r in clean_rows for s in r["licence"].split("; ") if s}),
    }
    (out / "cleaning_report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def _write(path: Path, columns: List[str], rows: List[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=columns, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
