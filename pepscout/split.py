"""Cluster-aware train/test split.

Leakage is the main trap: peptides of one family differ by a few residues, so a
random split puts near-copies on both sides and metrics look great while the
model has only memorised families. Cluster first, then split whole clusters.
"""
from __future__ import annotations

import random
from typing import Dict, List, Sequence, Set, Tuple


def kmers(seq: str, k: int = 3) -> Set[str]:
    s = seq.upper()
    return {s[i:i + k] for i in range(len(s) - k + 1)}


def jaccard(a: Set[str], b: Set[str]) -> float:
    return len(a & b) / len(a | b) if (a or b) else 0.0


def cluster_by_kmers(seqs: Dict[str, str], k: int = 3, threshold: float = 0.5) -> List[List[str]]:
    """Greedy clustering by k-mer Jaccard similarity to a cluster representative.

    seqs: id -> sequence. Longest sequences become representatives first, so the
    result is deterministic for a given input order.
    """
    sets = {i: kmers(s, k) for i, s in seqs.items()}
    clusters: List[Tuple[str, List[str]]] = []
    # Inverted index k-mer -> indices of clusters whose representative has it. A new
    # sequence is only compared with representatives it shares a k-mer with, and the
    # FIRST qualifying cluster wins, so the result equals the naive all-pairs scan.
    index: Dict[str, List[int]] = {}
    for i in sorted(seqs, key=lambda x: -len(seqs[x])):
        a = sets[i]
        placed = -1
        if threshold <= 0:
            placed = 0 if clusters else -1
        else:
            shared: Dict[int, int] = {}
            for km in a:
                for c in index.get(km, ()):
                    shared[c] = shared.get(c, 0) + 1
            for c in sorted(shared):
                inter = shared[c]
                union = len(a) + len(sets[clusters[c][0]]) - inter
                if union and inter / union >= threshold:
                    placed = c
                    break
        if placed >= 0:
            clusters[placed][1].append(i)
        else:
            clusters.append((i, [i]))
            for km in a:
                index.setdefault(km, []).append(len(clusters) - 1)
    return [members for _, members in clusters]


def group_split(clusters: Sequence[Sequence[str]], test_fraction: float = 0.2,
                seed: int = 42) -> Tuple[List[str], List[str]]:
    """Assign whole clusters to train or test so near-duplicates never straddle the split."""
    rng = random.Random(seed)
    order = [list(c) for c in clusters]
    rng.shuffle(order)
    total = sum(len(c) for c in order)
    train: List[str] = []
    test: List[str] = []
    for c in order:
        (test if len(test) < test_fraction * total else train).extend(c)
    return train, test


def cluster_stats(clusters: Sequence[Sequence[str]]) -> dict:
    sizes = sorted(len(c) for c in clusters)
    if not sizes:
        return {"n_clusters": 0, "largest": 0, "median": 0, "singletons": 0}
    mid = len(sizes) // 2
    median = sizes[mid] if len(sizes) % 2 else (sizes[mid - 1] + sizes[mid]) / 2
    return {
        "n_clusters": len(sizes), "largest": sizes[-1], "median": median,
        "singletons": sum(1 for s in sizes if s == 1),
    }
