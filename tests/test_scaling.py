"""The fast clustering / Pareto code must give exactly the naive all-pairs answer."""
import random

from pepscout import ranking, split

AA = "ACDEFGHIKLMNPQRSTVWY"


def _naive_clusters(seqs, k, th):
    sets = {i: split.kmers(s, k) for i, s in seqs.items()}
    out = []
    for i in sorted(seqs, key=lambda x: -len(seqs[x])):
        for rep, members in out:
            if split.jaccard(sets[i], sets[rep]) >= th:
                members.append(i)
                break
        else:
            out.append((i, [i]))
    return [m for _, m in out]


def _family_seqs(rng, n=120):
    bases = ["".join(rng.choice(AA) for _ in range(rng.randint(8, 30))) for _ in range(6)]
    seqs = {}
    for n_ in range(n):
        s = list(rng.choice(bases))
        for _ in range(rng.randint(0, 6)):
            s[rng.randrange(len(s))] = rng.choice(AA)
        seqs["s%d" % n_] = "".join(s)
    return seqs


def test_clustering_matches_naive():
    rng = random.Random(5)
    for _ in range(5):
        seqs = _family_seqs(rng)
        for th in (0.0, 0.3, 0.5, 0.8):
            assert split.cluster_by_kmers(seqs, 3, th) == _naive_clusters(seqs, 3, th)


def test_pareto_matches_naive_including_ties():
    rng = random.Random(9)
    rows = {"r%d" % n: tuple(rng.choice([0, 0.5, 1, rng.random()]) for _ in range(6)) for n in range(200)}
    naive = [i for i in rows if not any(ranking.dominates(rows[j], rows[i]) for j in rows if j != i)]
    assert ranking.pareto_front(rows) == naive
