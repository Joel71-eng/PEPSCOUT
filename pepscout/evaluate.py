"""Benchmark metrics in pure Python, with bootstrap confidence intervals.

Implemented without scikit-learn so the core install stays light. The test suite
cross-checks AUROC and MCC against scikit-learn when it is installed.
"""
from __future__ import annotations

import math
import random
from typing import Callable, Dict, List, Sequence, Tuple

NAN = float("nan")


def _counts(y: Sequence[int], s: Sequence[float], threshold: float) -> Tuple[int, int, int, int]:
    tp = fp = tn = fn = 0
    for yi, si in zip(y, s):
        pred = si >= threshold
        if yi and pred:
            tp += 1
        elif yi:
            fn += 1
        elif pred:
            fp += 1
        else:
            tn += 1
    return tp, fp, tn, fn


def auroc(y: Sequence[int], s: Sequence[float]) -> float:
    """Area under the ROC curve via the rank-sum statistic (ties get average ranks)."""
    n_pos = sum(1 for v in y if v)
    n_neg = len(y) - n_pos
    if n_pos == 0 or n_neg == 0:
        return NAN
    order = sorted(range(len(s)), key=lambda i: s[i])
    ranks = [0.0] * len(s)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and s[order[j + 1]] == s[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for t in range(i, j + 1):
            ranks[order[t]] = avg
        i = j + 1
    rank_sum = sum(ranks[i] for i in range(len(y)) if y[i])
    return (rank_sum - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def mcc(y: Sequence[int], s: Sequence[float], threshold: float = 0.5) -> float:
    tp, fp, tn, fn = _counts(y, s, threshold)
    denom = math.sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    return 0.0 if denom == 0 else (tp * tn - fp * fn) / denom


def precision(y: Sequence[int], s: Sequence[float], threshold: float = 0.5) -> float:
    tp, fp, _, _ = _counts(y, s, threshold)
    return 0.0 if tp + fp == 0 else tp / (tp + fp)


def recall(y: Sequence[int], s: Sequence[float], threshold: float = 0.5) -> float:
    tp, _, _, fn = _counts(y, s, threshold)
    return 0.0 if tp + fn == 0 else tp / (tp + fn)


def precision_at_k(y: Sequence[int], s: Sequence[float], k: int = 20) -> float:
    """Expected share of true actives in the top k.

    Tied scores at the cut-off are averaged rather than broken by input order,
    which would otherwise bias saturating scores such as the charge baseline.
    """
    n = len(y)
    if n == 0:
        return NAN
    k = max(1, min(k, n))
    groups: Dict[float, List[int]] = {}
    for yi, si in zip(y, s):
        groups.setdefault(si, []).append(1 if yi else 0)
    taken, hits = 0, 0.0
    for score in sorted(groups, reverse=True):
        g = groups[score]
        if taken + len(g) <= k:
            hits += sum(g)
            taken += len(g)
        else:
            hits += (k - taken) * sum(g) / len(g)
            break
        if taken == k:
            break
    return hits / k


def roc_points(y: Sequence[int], s: Sequence[float]) -> List[Tuple[float, float]]:
    """(false positive rate, true positive rate) points, tied scores handled as one step."""
    n_pos = sum(1 for v in y if v)
    n_neg = len(y) - n_pos
    if n_pos == 0 or n_neg == 0:
        return [(0.0, 0.0), (1.0, 1.0)]
    pts = [(0.0, 0.0)]
    tp = fp = 0
    paired = sorted(zip(s, y), key=lambda t: -t[0])
    i = 0
    while i < len(paired):
        j = i
        while j < len(paired) and paired[j][0] == paired[i][0]:
            tp += 1 if paired[j][1] else 0
            fp += 0 if paired[j][1] else 1
            j += 1
        pts.append((fp / n_neg, tp / n_pos))
        i = j
    return pts


def bootstrap_ci(metric: Callable[[Sequence[int], Sequence[float]], float], y: Sequence[int],
                 s: Sequence[float], n_boot: int = 1000, seed: int = 42,
                 alpha: float = 0.05) -> Tuple[float, float, float]:
    """Return (point estimate, lower, upper) with a percentile bootstrap interval.

    Resamples that contain only one class are skipped. If too few valid
    resamples remain, the interval is NaN.
    """
    point = metric(y, s)
    rng = random.Random(seed)
    n = len(y)
    vals: List[float] = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        yb = [y[i] for i in idx]
        if 0 < sum(yb) < n:
            v = metric(yb, [s[i] for i in idx])
            if not math.isnan(v):
                vals.append(v)
    if len(vals) < max(10, n_boot // 10):
        return point, NAN, NAN
    vals.sort()
    lo = vals[int((alpha / 2) * len(vals))]
    hi = vals[min(len(vals) - 1, int((1 - alpha / 2) * len(vals)))]
    return point, lo, hi


def cluster_bootstrap_ci(metric: Callable[[Sequence[int], Sequence[float]], float], y: Sequence[int],
                         s: Sequence[float], groups: Sequence, n_boot: int = 1000, seed: int = 42,
                         alpha: float = 0.05) -> Tuple[float, float, float]:
    """Percentile bootstrap that resamples whole clusters (``groups[i]`` is peptide i's cluster).

    Close relatives are not independent, so resampling single peptides gives intervals that are too narrow.
    """
    point = metric(y, s)
    members: Dict[object, List[int]] = {}
    for i, g in enumerate(groups):
        members.setdefault(g, []).append(i)
    keys = list(members)
    rng = random.Random(seed)
    vals: List[float] = []
    for _ in range(n_boot):
        idx = [i for _ in keys for i in members[keys[rng.randrange(len(keys))]]]
        yb = [y[i] for i in idx]
        if 0 < sum(yb) < len(yb):
            v = metric(yb, [s[i] for i in idx])
            if not math.isnan(v):
                vals.append(v)
    if len(vals) < max(10, n_boot // 10):
        return point, NAN, NAN
    vals.sort()
    lo = vals[int((alpha / 2) * len(vals))]
    hi = vals[min(len(vals) - 1, int((1 - alpha / 2) * len(vals)))]
    return point, lo, hi


def evaluate(y: Sequence[int], s: Sequence[float], threshold: float = 0.5, top_k: int = 20,
             n_boot: int = 1000, seed: int = 42, groups: Sequence = None) -> Dict[str, Tuple[float, float, float]]:
    """All headline metrics, each as (value, ci_low, ci_high). With ``groups`` the bootstrap resamples clusters."""
    metrics = {
        "auroc": auroc,
        "mcc": lambda a, b: mcc(a, b, threshold),
        "precision": lambda a, b: precision(a, b, threshold),
        "recall": lambda a, b: recall(a, b, threshold),
        f"precision_at_{top_k}": lambda a, b: precision_at_k(a, b, top_k),
    }
    if groups is not None:
        return {name: cluster_bootstrap_ci(fn, y, s, groups, n_boot, seed) for name, fn in metrics.items()}
    return {name: bootstrap_ci(fn, y, s, n_boot, seed) for name, fn in metrics.items()}
