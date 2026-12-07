"""The worked example: references, negative controls, variants and a cyclotide, screened end to end.

Everything in the output is a prediction or a heuristic flag. None is an
experimental result, and the reference peptides' activity against Klebsiella is
NOT verified here: the science lead should replace them with verified positive
controls (role ``positive_control``) before the entry is written.
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Optional, Sequence

from . import api, plots
from .config import load_config
from .controls import build_example_records
from .pipeline import ScreenResult
from .provenance import sha256_text
from .seqio import ParseResult, read_file

PACKAGED_LIBRARY = Path(__file__).parent / "data" / "example_library.csv"


def controls_summary(result: ScreenResult) -> list:
    """Compare each scrambled control with its parent (same composition, shuffled order)."""
    by_id = {r["id"]: r for r in result.rows}
    out = []
    for r in result.rows:
        if r["role"] != "negative_control" or not r["id"].startswith("scr_"):
            continue
        parent = by_id.get(r["id"][4:])
        if parent is None:
            continue
        out.append({
            "parent": parent["id"], "control": r["id"],
            "parent_rank": parent["rank"], "control_rank": r["rank"],
            "parent_score": parent["weighted_score"], "control_score": r["weighted_score"],
            "parent_obj_activity": parent["obj_activity"], "control_obj_activity": r["obj_activity"],
            "parent_obj_safety": parent["obj_safety"], "control_obj_safety": r["obj_safety"],
        })
    return out


def tradeoff_figure(result: ScreenResult) -> str:
    groups = {}
    for r in result.rows:
        label = r["role"] or "unlabelled"
        groups.setdefault(label, []).append((r["gut_score"], r["producibility"], f'{r["id"]} (rank {r["rank"]})'))
    return plots.scatter_svg(
        groups, "Trade-off: gut-liability score vs design-for-production score (predicted)",
        "gut score (heuristic, higher = fewer cut sites)", "design-for-production score",
    )


def run_example(out_dir, panel: str = "klebsiella", seed: Optional[int] = None, n_variants: int = 6,
                library: Optional[str] = None, template: Optional[str] = None,
                reference_fastas: Sequence = ()) -> ScreenResult:
    cfg = load_config(panel)
    seed = cfg["seed"] if seed is None else seed
    lib_path = Path(library) if library else PACKAGED_LIBRARY
    base = read_file(lib_path, max_length=cfg["max_input_length"])
    records = build_example_records(base.records, seed, n_variants, template)
    parsed = ParseResult(records=records, issues=base.issues)
    signature = "\n".join(f"{r.id},{r.sequence},{r.role},{r.cyclic}" for r in records)
    result = api.screen_parsed(parsed, cfg, sha256_text(signature), reference_fastas, seed=seed)
    figure = tradeoff_figure(result)
    api.save_outputs(result, out_dir, {"Trade-off plot": figure}, title="PepScout worked example (predictions only)")
    out = Path(out_dir)
    (out / "tradeoff.svg").write_text(figure, encoding="utf-8", newline="\n")
    rows = controls_summary(result)
    if rows:
        with open(out / "controls_summary.csv", "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    return result
