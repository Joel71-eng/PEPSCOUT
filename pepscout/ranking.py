"""Multi-objective ranking: Pareto front, weighted rank, sensitivity, diverse shortlist.

All objectives are higher-is-better numbers in [0, 1]. Weights come from the
config and are logged with every run.
"""
from __future__ import annotations

from typing import Dict, Iterable, List, Sequence, Tuple


def dominates(a: Sequence[float], b: Sequence[float]) -> bool:
    """a dominates b if a >= b on every objective and > on at least one (higher is better)."""
    return all(x >= y for x, y in zip(a, b)) and any(x > y for x, y in zip(a, b))


def pareto_front(rows: Dict[str, Sequence[float]]) -> List[str]:
    """rows: id -> tuple of objective values. Returns ids not dominated by any other row."""
    ids = list(rows)
    # A dominator always has a strictly larger objective sum, so scanning in descending
    # sum order only needs to compare against the front found so far (dominance is
    # transitive). Output keeps the input order.
    front: List[str] = []
    for i in sorted(ids, key=lambda x: -sum(rows[x])):
        if not any(dominates(rows[j], rows[i]) for j in front):
            front.append(i)
    keep = set(front)
    return [i for i in ids if i in keep]


def weighted_rank(rows: Dict[str, Sequence[float]], weights: Sequence[float]) -> List[Tuple[str, float]]:
    """Return (id, score) sorted best first; ties broken by id so output is deterministic."""
    total = sum(weights)
    if total <= 0:
        raise ValueError("weights must have a positive sum")
    score = {i: sum(w * v for w, v in zip(weights, vals)) / total for i, vals in rows.items()}
    return sorted(score.items(), key=lambda kv: (-kv[1], kv[0]))


def ordinal_ranks(ordered: Iterable[Tuple[str, float]]) -> Dict[str, int]:
    """1-based ranks from a best-first list. Ties are broken by the list order (id)."""
    return {pid: n for n, (pid, _) in enumerate(ordered, start=1)}


def sensitivity_ranks(rows: Dict[str, Sequence[float]], weight_sets: Dict[str, Sequence[float]]) -> Dict[str, Dict[str, int]]:
    """Rank of every id under each alternative weight set: {set_name: {id: rank}}."""
    return {name: ordinal_ranks(weighted_rank(rows, ws)) for name, ws in sorted(weight_sets.items())}


def diverse_shortlist(order: Sequence[str], cluster_of: Dict[str, str], size: int, max_per_cluster: int) -> List[str]:
    """Walk a best-first list, keeping at most ``max_per_cluster`` per cluster, up to ``size``."""
    count: Dict[str, int] = {}
    out: List[str] = []
    for pid in order:
        c = cluster_of[pid]
        if count.get(c, 0) >= max_per_cluster:
            continue
        count[c] = count.get(c, 0) + 1
        out.append(pid)
        if len(out) == size:
            break
    return out
