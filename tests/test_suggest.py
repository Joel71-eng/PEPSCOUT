import random

from pepscout.config import load_config
from pepscout.features import describe
from pepscout.pipeline import check_filters
from pepscout.predictors.baseline import HaemolysisProxy
from pepscout.suggest import suggest

AA = "ACDEFGHIKLMNPQRSTVWY"


def _synthetic(n=300, informative=True, seed=0):
    """SYNTHETIC data: 'active' = cationic and moderately hydrophobic (informative) or coin flip."""
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        L = rng.randint(12, 28)
        s = "".join(rng.choice("KRLLIVFAGSTW" if i % 2 else AA) for _ in range(L))
        d = describe(s)
        y = int(d["charge"] >= 3 and 0.3 <= d["hydrophobic_fraction"] <= 0.6) if informative else rng.randint(0, 1)
        rows.append((f"p{i}", s, y))
    return rows


def test_guard_rails_hold_for_every_suggestion():
    cfg = load_config("klebsiella")
    rows = _synthetic()
    res = suggest(rows, cfg, n=15, seed=1)
    assert res.suggestions, res.notes
    haem, known = HaemolysisProxy(), {s for _, s, _ in rows}
    for s in res.suggestions:
        assert s.sequence not in known                       # novel
        assert not check_filters(s.sequence, describe(s.sequence), cfg["filters"])
        assert haem.predict([s.sequence])[s.sequence] <= haem.predict([s.parent_sequence])[s.parent_sequence] + 1e-9
        assert ("C" not in s.sequence) or ("C" in s.parent_sequence)
        assert s.mutations


def test_deterministic_for_a_seed():
    cfg = load_config("klebsiella")
    rows = _synthetic()
    a = [s.sequence for s in suggest(rows, cfg, n=10, seed=3).suggestions]
    b = [s.sequence for s in suggest(rows, cfg, n=10, seed=3).suggestions]
    assert a == b


def test_informative_labels_mark_model_reliable_and_random_labels_do_not():
    cfg = load_config("klebsiella")
    good = suggest(_synthetic(informative=True), cfg, n=5, seed=1)
    bad = suggest(_synthetic(informative=False, seed=4), cfg, n=5, seed=1)
    assert good.reliable and good.model_auroc > 0.7
    assert not bad.reliable and any("random edits" in n for n in bad.notes)


def test_too_little_data_gives_no_suggestions():
    cfg = load_config("klebsiella")
    res = suggest([("a", "KKLLKKLLKK", 1), ("b", "GGSSGGSSGG", 0)], cfg)
    assert res.suggestions == [] and res.notes


def test_zero_tolerance_never_raises_haemolysis_even_if_asked_loosely_by_default():
    cfg = load_config("klebsiella")
    res = suggest(_synthetic(), cfg, n=30, seed=2, max_haemolysis_rise=0.0)
    assert all(s.haemolysis_proxy <= s.parent_haemolysis_proxy + 1e-9 for s in res.suggestions)
