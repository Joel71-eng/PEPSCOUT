import math

import pytest

from pepscout import evaluate as E
from pepscout import ranking as R
from pepscout import split as S


# ---------------- ranking ----------------
def test_dominates_and_pareto():
    assert R.dominates((1, 1), (0, 1))
    assert not R.dominates((1, 1), (1, 1))
    assert not R.dominates((1, 0), (0, 1))
    rows = {"a": (1, 0), "b": (0, 1), "c": (0.5, 0.5), "d": (0.4, 0.4)}
    assert sorted(R.pareto_front(rows)) == ["a", "b", "c"]


def test_weighted_rank_is_deterministic_with_ties():
    rows = {"b": (1.0, 0.0), "a": (0.0, 1.0)}
    assert R.weighted_rank(rows, (1, 1)) == [("a", 0.5), ("b", 0.5)]  # tie broken by id


def test_weights_scale_invariant_and_validated():
    rows = {"a": (1, 0), "b": (0, 1)}
    assert R.weighted_rank(rows, (3, 1))[0][0] == "a"
    assert R.weighted_rank(rows, (30, 10)) == [(k, pytest.approx(v * 1)) for k, v in R.weighted_rank(rows, (3, 1))]
    with pytest.raises(ValueError):
        R.weighted_rank(rows, (0, 0))


def test_sensitivity_changes_order():
    rows = {"a": (1, 0), "b": (0, 1)}
    s = R.sensitivity_ranks(rows, {"first": (1, 0), "second": (0, 1)})
    assert s["first"] == {"a": 1, "b": 2} and s["second"] == {"b": 1, "a": 2}


def test_diverse_shortlist_caps_per_cluster():
    order = ["a1", "a2", "a3", "b1", "c1"]
    cl = {"a1": "A", "a2": "A", "a3": "A", "b1": "B", "c1": "C"}
    assert R.diverse_shortlist(order, cl, 4, 2) == ["a1", "a2", "b1", "c1"]
    assert R.diverse_shortlist(order, cl, 2, 2) == ["a1", "a2"]


# ---------------- split ----------------
def test_clustering_groups_near_duplicates():
    seqs = {"a": "GIGKFLHSAKKFGKAFVGEIMNS", "a2": "GIGKFLHSAKKFGKAFVGEIMNT", "z": "WWWPPPYYYQQQNNNDDD"}
    clusters = S.cluster_by_kmers(seqs, k=3, threshold=0.5)
    sets = [set(c) for c in clusters]
    assert {"a", "a2"} in sets and {"z"} in sets


def test_group_split_never_splits_a_cluster_and_is_reproducible():
    clusters = [[f"c{i}_{j}" for j in range(i % 4 + 1)] for i in range(30)]
    train, test = S.group_split(clusters, 0.3, seed=1)
    assert not set(train) & set(test)
    assert sorted(train + test) == sorted(x for c in clusters for x in c)
    for c in clusters:
        assert set(c) <= set(train) or set(c) <= set(test)
    assert (train, test) == S.group_split(clusters, 0.3, seed=1)
    assert (train, test) != S.group_split(clusters, 0.3, seed=2)


# ---------------- evaluate ----------------
Y = [1, 1, 1, 0, 0, 0, 1, 0, 1, 0]
SC = [0.9, 0.8, 0.35, 0.4, 0.2, 0.1, 0.7, 0.6, 0.55, 0.3]


def test_perfect_and_inverse_auroc():
    assert E.auroc([1, 1, 0, 0], [0.9, 0.8, 0.2, 0.1]) == 1.0
    assert E.auroc([1, 1, 0, 0], [0.1, 0.2, 0.8, 0.9]) == 0.0
    assert E.auroc([1, 0], [0.5, 0.5]) == 0.5  # ties
    assert math.isnan(E.auroc([1, 1], [0.1, 0.2]))


def test_metrics_match_scikit_learn():
    sk = pytest.importorskip("sklearn.metrics")
    assert E.auroc(Y, SC) == pytest.approx(sk.roc_auc_score(Y, SC))
    pred = [int(s >= 0.5) for s in SC]
    assert E.mcc(Y, SC, 0.5) == pytest.approx(sk.matthews_corrcoef(Y, pred))
    assert E.precision(Y, SC, 0.5) == pytest.approx(sk.precision_score(Y, pred))
    assert E.recall(Y, SC, 0.5) == pytest.approx(sk.recall_score(Y, pred))


def test_auroc_with_many_ties_matches_scikit_learn():
    sk = pytest.importorskip("sklearn.metrics")
    y = [1, 0, 1, 0, 1, 0, 1, 0, 0, 1]
    s = [0.5, 0.5, 0.5, 0.2, 1.0, 1.0, 0.2, 0.5, 0.2, 1.0]
    assert E.auroc(y, s) == pytest.approx(sk.roc_auc_score(y, s))


def test_precision_at_k_basic_and_tie_averaging():
    assert E.precision_at_k([1, 1, 0, 0], [0.9, 0.8, 0.2, 0.1], 2) == 1.0
    # all scores tied: expected precision equals the base rate, not input order
    assert E.precision_at_k([1, 1, 0, 0], [0.5] * 4, 2) == pytest.approx(0.5)
    assert E.precision_at_k([1, 0], [0.9, 0.1], 50) == 0.5  # k capped at n


def test_mcc_degenerate_is_zero():
    assert E.mcc([1, 0, 1], [0.9, 0.9, 0.9]) == 0.0


def test_roc_points_end_at_one_one():
    pts = E.roc_points(Y, SC)
    assert pts[0] == (0.0, 0.0) and pts[-1] == (1.0, 1.0)
    assert all(b[0] >= a[0] and b[1] >= a[1] for a, b in zip(pts, pts[1:]))


def test_bootstrap_ci_is_reproducible_and_brackets_estimate():
    y = [1, 0] * 30
    s = [0.8 if i % 2 == 0 else 0.3 for i in range(60)]
    s = [v + (0.5 if i % 7 == 0 else 0) for i, v in enumerate(s)]
    a = E.bootstrap_ci(E.auroc, y, s, 300, seed=3)
    assert a == E.bootstrap_ci(E.auroc, y, s, 300, seed=3)
    assert a[1] <= a[0] <= a[2]


def test_bootstrap_ci_is_nan_when_unusable():
    point, lo, hi = E.bootstrap_ci(E.auroc, [1, 1, 1], [0.1, 0.2, 0.3], 50, seed=1)
    assert math.isnan(point) and math.isnan(lo) and math.isnan(hi)
