"""Validate the heuristic haemolysis proxy against MEASURED haemolysis (science inputs, item A7).

Input: a table with a ``sequence`` column and one measurement column. The measurement can be
"percent haemolysis at a stated concentration" (higher = more haemolytic) or an HC50 in uM
(LOWER = more haemolytic; pass ``higher_is_more_haemolytic=False``). Take the rows from DBAASP
haemolysis entries and record the source, assay and concentration. Nothing is invented here.

Steps: (1) rank correlation (Spearman) between proxy and measurement; (2) optionally recalibrate
the two ramps on the TRAINING clusters only and report the correlation on the held-out clusters;
(3) freeze the ramps in the config once the science lead agrees.

A proxy that does not correlate must be reported as such, never used silently.
"""
from __future__ import annotations

import csv
import itertools
import math
from typing import Dict, List, Sequence, Tuple

from .features import validate
from .predictors.baseline import HaemolysisProxy
from .split import cluster_by_kmers, group_split


def _ranks(values: Sequence[float]) -> List[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for t in range(i, j + 1):
            ranks[order[t]] = (i + j) / 2.0 + 1.0
        i = j + 1
    return ranks


def spearman(x: Sequence[float], y: Sequence[float]) -> float:
    """Spearman rank correlation (average ranks for ties). NaN if either side is constant."""
    if len(x) != len(y) or len(x) < 3:
        return float("nan")
    rx, ry = _ranks(x), _ranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return float("nan") if den == 0 else num / den


def read_measurements(path, column: str) -> List[Tuple[str, str, float]]:
    """(id, sequence, measurement) from a CSV. Rows with unreadable values or sequences are skipped and counted by the caller."""
    out = []
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for n, row in enumerate(csv.DictReader(fh), start=1):
            row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
            try:
                seq, val = validate(row["sequence"]), float(row[column.lower()])
            except (KeyError, ValueError):
                continue
            out.append((row.get("id") or f"row{n}", seq, val))
    return out


def proxy_correlation(rows: Sequence[Tuple[str, str, float]], hf=(0.35, 0.65), moment=(0.3, 1.5),
                      higher_is_more_haemolytic: bool = True) -> float:
    pred = HaemolysisProxy(hf, moment).predict([s for _, s, _ in rows])
    meas = [v if higher_is_more_haemolytic else -v for _, _, v in rows]
    return spearman([pred[s] for _, s, _ in rows], meas)


def recalibrate(rows: Sequence[Tuple[str, str, float]], cfg, higher_is_more_haemolytic: bool = True,
                seed: int = 42) -> Dict[str, object]:
    """Grid-search the ramps on training clusters only; report train and held-out correlation."""
    rk = cfg["ranking"]["cluster"]
    clusters = cluster_by_kmers({i: s for i, s, _ in rows}, rk["k"], rk["threshold"])
    train_ids, test_ids = group_split(clusters, cfg["benchmark"]["test_fraction"], seed)
    train = [r for r in rows if r[0] in set(train_ids)]
    test = [r for r in rows if r[0] in set(test_ids)]
    current = (tuple(cfg["haemolysis_proxy"]["hydrophobic_fraction"]), tuple(cfg["haemolysis_proxy"]["moment"]))
    best, best_rho = current, proxy_correlation(train, *current, higher_is_more_haemolytic)
    grid = itertools.product(((.25, .55), (.25, .65), (.30, .65), (.35, .65), (.35, .75), (.40, .75)),
                             ((.2, 1.0), (.2, 1.5), (.3, 1.0), (.3, 1.5), (.3, 2.0), (.5, 1.5), (.5, 2.0)))
    for hf, mo in grid:
        rho = proxy_correlation(train, hf, mo, higher_is_more_haemolytic)
        if not math.isnan(rho) and (math.isnan(best_rho) or rho > best_rho):
            best, best_rho = (hf, mo), rho
    return {
        "n_train": len(train), "n_test": len(test), "current_ramps": current, "best_ramps_on_train": best,
        "rho_train_current": proxy_correlation(train, *current, higher_is_more_haemolytic),
        "rho_train_best": best_rho,
        "rho_test_current": proxy_correlation(test, *current, higher_is_more_haemolytic),
        "rho_test_best": proxy_correlation(test, *best, higher_is_more_haemolytic),
        "note": "Adopt new ramps only if the held-out correlation improves; then freeze them in the config.",
    }
