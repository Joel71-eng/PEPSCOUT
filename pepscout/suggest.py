"""Safety-constrained sequence suggester.

Idea: learn what separates active from inactive peptides in a dataset the user
supplies, then propose small, conservative edits of the dataset's own actives.
Nothing is generated from scratch and nothing is optimised for harm.

Guard rails (all enforced in code and covered by tests/test_suggest.py):

* The haemolysis-risk proxy of a suggestion may never exceed that of its parent
  (``max_haemolysis_rise`` defaults to 0), nor an absolute ceiling.
* A suggestion must pass the panel's property filters (length, charge, ...).
* No cysteine is introduced; residues come only from the conservative swap map.
* A suggestion identical to a peptide already in the dataset is dropped (novelty).
* The model is checked on a cluster-held-out split first. If it does not beat the
  charge baseline there, the result is flagged ``reliable = False`` and the UI
  says so: a suggestion from a model that cannot predict is only a random edit.

A suggestion is a hypothesis for a lab to test, never a result.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from .config import Config
from .controls import MUTATION_MAP
from .evaluate import auroc
from .features import describe, validate
from .pipeline import check_filters
from .predictors.baseline import ChargeBaseline, HaemolysisProxy
from .predictors.trained import LogisticDescriptorModel
from .split import cluster_by_kmers, group_split, jaccard, kmers

MAX_TRAIN_ROWS = 4000  # pure-Python training cost grows with rows; the cap keeps the web app responsive


@dataclass
class Suggestion:
    sequence: str
    parent_id: str
    parent_sequence: str
    mutations: str
    p_active: float
    parent_p_active: float
    haemolysis_proxy: float
    parent_haemolysis_proxy: float
    novelty: float  # 1 - highest 3-mer Jaccard similarity to any dataset peptide

    def as_row(self) -> dict:
        return {
            "sequence": self.sequence, "parent_id": self.parent_id, "mutations": self.mutations,
            "p_active": round(self.p_active, 3), "parent_p_active": round(self.parent_p_active, 3),
            "gain": round(self.p_active - self.parent_p_active, 3),
            "haemolysis_proxy": round(self.haemolysis_proxy, 3),
            "parent_haemolysis_proxy": round(self.parent_haemolysis_proxy, 3),
            "novelty": round(self.novelty, 3),
        }


@dataclass
class SuggestResult:
    suggestions: List[Suggestion] = field(default_factory=list)
    reliable: bool = False
    model_auroc: Optional[float] = None
    baseline_auroc: Optional[float] = None
    n_train: int = 0
    n_actives: int = 0
    rejected: Dict[str, int] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)


def _mutations(parent: str, child: str) -> str:
    return ",".join(f"{a}{i + 1}{b}" for i, (a, b) in enumerate(zip(parent, child)) if a != b)


def check_model(rows: Sequence[Tuple[str, int]], cfg: Config, seed: int) -> Tuple[Optional[float], Optional[float], str]:
    """Cluster-held-out AUROC of the descriptor model and of the charge baseline."""
    seqs = {str(i): s for i, (s, _) in enumerate(rows)}
    label = {str(i): y for i, (_, y) in enumerate(rows)}
    clusters = cluster_by_kmers(seqs, cfg["ranking"]["cluster"]["k"], cfg["ranking"]["cluster"]["threshold"])
    for attempt in range(50):
        train, test = group_split(clusters, 0.25, seed + attempt)
        if len({label[i] for i in train}) == 2 and len({label[i] for i in test}) == 2:
            break
    else:
        return None, None, "not enough clusters with both classes to hold any out"
    model = LogisticDescriptorModel().fit([seqs[i] for i in train], [label[i] for i in train])
    y = [label[i] for i in test]
    ts = [seqs[i] for i in test]
    pm, pb = model.predict(ts), ChargeBaseline().predict(ts)
    return auroc(y, [pm[s] for s in ts]), auroc(y, [pb[s] for s in ts]), ""


def suggest(rows: Sequence[Tuple[str, str, int]], cfg: Config, n: int = 20, seed: int = 42,
            max_haemolysis_rise: float = 0.0, haemolysis_ceiling: float = 0.75,
            max_parents: int = 40, tries_per_parent: int = 60) -> SuggestResult:
    """rows: (id, sequence, label) with label 1 = active, 0 = inactive."""
    res = SuggestResult()
    clean: List[Tuple[str, str, int]] = []
    for pid, seq, y in rows:
        try:
            clean.append((str(pid), validate(seq), int(y)))
        except ValueError:
            res.rejected["invalid sequence in training data"] = res.rejected.get("invalid sequence in training data", 0) + 1
    if len(clean) > MAX_TRAIN_ROWS:
        rng = random.Random(seed)
        clean = rng.sample(clean, MAX_TRAIN_ROWS)
        res.notes.append(f"dataset has more than {MAX_TRAIN_ROWS} rows: a random {MAX_TRAIN_ROWS} were used for training")
    actives = [r for r in clean if r[2] == 1]
    res.n_train, res.n_actives = len(clean), len(actives)
    if len(actives) < 5 or len(clean) - len(actives) < 5:
        res.notes.append("need at least 5 actives and 5 inactives to learn anything; no suggestions were made")
        return res

    m_auc, b_auc, why = check_model([(s, y) for _, s, y in clean], cfg, seed)
    res.model_auroc, res.baseline_auroc = m_auc, b_auc
    if m_auc is None:
        res.notes.append(f"model could not be checked ({why}); treat suggestions as untested")
    else:
        res.reliable = m_auc >= 0.6 and m_auc > b_auc
        if not res.reliable:
            res.notes.append(
                f"held-out AUROC {m_auc:.2f} does not clearly beat the charge baseline ({b_auc:.2f}): "
                "the suggestions below are close to random edits and should not be trusted")

    model = LogisticDescriptorModel().fit([s for _, s, _ in clean], [y for _, _, y in clean])
    haem = HaemolysisProxy()
    known = {s for _, s, _ in clean}
    known_sets = [kmers(s, 3) for s in known]
    filters = cfg["filters"]
    rng = random.Random(seed)

    parents = sorted(actives, key=lambda r: r[0])
    if len(parents) > max_parents:
        parents = rng.sample(parents, max_parents)
        parents.sort(key=lambda r: r[0])
    p_par = model.predict([s for _, s, _ in parents])
    h_par = haem.predict([s for _, s, _ in parents])

    def reject(reason: str) -> None:
        res.rejected[reason] = res.rejected.get(reason, 0) + 1

    pool: Dict[str, Suggestion] = {}
    for pid, parent, _ in parents:
        cand = set()
        for _ in range(tries_per_parent):
            chars = list(parent)
            for pos in rng.sample(range(len(chars)), k=min(rng.randint(1, 3), len(chars))):
                chars[pos] = MUTATION_MAP[chars[pos]]
            child = "".join(chars)
            if child != parent:
                cand.add(child)
        for child in sorted(cand):
            if "C" in child and "C" not in parent:
                reject("would introduce cysteine")
                continue
            if child in known:
                reject("already in the dataset")
                continue
            if child in pool:
                continue
            reasons = check_filters(child, describe(child), filters)
            if reasons:
                reject("fails panel property filters")
                continue
            hc = haem.predict([child])[child]
            if hc > h_par[parent] + max_haemolysis_rise + 1e-12 or hc > haemolysis_ceiling:
                reject("haemolysis-risk proxy not lower than the parent's")
                continue
            pc = model.predict([child])[child]
            ks = kmers(child, 3)
            sim = max((jaccard(ks, k) for k in known_sets), default=0.0)
            pool[child] = Suggestion(child, pid, parent, _mutations(parent, child), pc, p_par[parent],
                                     hc, h_par[parent], 1.0 - sim)

    ranked = sorted(pool.values(), key=lambda s: (-s.p_active, s.haemolysis_proxy, s.sequence))
    per_parent: Dict[str, int] = {}
    for s in ranked:  # diversity: at most max(2, n/4) suggestions from any one parent
        if per_parent.get(s.parent_id, 0) >= max(2, n // 4):
            continue
        per_parent[s.parent_id] = per_parent.get(s.parent_id, 0) + 1
        res.suggestions.append(s)
        if len(res.suggestions) >= n:
            break
    if not res.suggestions:
        res.notes.append("no variant passed every guard rail; try a different panel or more data")
    return res
