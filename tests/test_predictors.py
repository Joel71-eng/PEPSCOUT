import json
import shutil

import pytest

from pepscout.predictors import (CachedPredictor, ChargeBaseline, HaemolysisProxy,
                                 LogisticDescriptorModel, Predictor)
from pepscout.predictors import external
from pepscout.predictors.base import ExternalToolError

# Layout copied from a REAL Macrel 1.6.1 run with --keep-negatives (2026-12-06).
MOCK_MACREL = (
    "# Prediction from macrel v1.6.1\n"
    "Access\tSequence\tAMP_family\tis_AMP\tAMP_probability\tHemolytic\tHemolytic_probability\n"
    "s0\tGIGKFLHSAKKFGKAFVGEIMNS\tCLP\tTrue\t0.950\tHemo\t0.911\n"
    "s1\tDDEEDDEEDDEEDDEEDDEE\tALP\tFalse\t0.436\tNonHemo\t0.069\n"
)
# The same table WITHOUT --keep-negatives: the non-AMP row is silently absent.
MOCK_MACREL_DEFAULT = (
    "# Prediction from macrel v1.6.1\n"
    "Access\tSequence\tAMP_family\tAMP_probability\tHemolytic\tHemolytic_probability\n"
    "s0\tGIGKFLHSAKKFGKAFVGEIMNS\tCLP\t0.950\tHemo\t0.911\n"
)


def test_charge_baseline_bounds():
    out = ChargeBaseline().predict(["KKKKKKKKKK", "DDDD", "KKKK"])
    assert out["KKKKKKKKKK"] == 1.0 and out["DDDD"] == 0.0 and out["KKKK"] == pytest.approx(0.5)


def test_haemolysis_proxy_orders_and_bounds():
    p = HaemolysisProxy().predict(["KKKKKKKKKKKK", "LLLLLLLLLLLL", "KLLKKLLKLLKK"])
    assert all(0 <= v <= 1 for v in p.values())
    assert p["KKKKKKKKKKKK"] < p["LLLLLLLLLLLL"]


def test_logistic_model_learns_charge_and_is_deterministic(tmp_path):
    pos = ["KKKKLLLLKKKK", "KRKRLLAAKRKR", "KKRKFLLKKRKK", "RRKKLLLAKKRR"]
    neg = ["DDEEAAAADDEE", "GGSSTTGGSSTT", "DEDEAAGGDEDE", "SSTTNNQQSSTT"]
    m1 = LogisticDescriptorModel().fit(pos + neg, [1] * 4 + [0] * 4)
    m2 = LogisticDescriptorModel().fit(pos + neg, [1] * 4 + [0] * 4)
    assert m1.weights == m2.weights and m1.bias == m2.bias
    scores = m1.predict(pos + neg)
    assert min(scores[s] for s in pos) > max(scores[s] for s in neg)
    path = tmp_path / "m.json"
    m1.save(path)
    assert LogisticDescriptorModel.load(path).predict(pos) == m1.predict(pos)


def test_logistic_model_errors():
    with pytest.raises(ValueError):
        LogisticDescriptorModel().fit(["KKKK", "LLLL"], [1, 1])
    with pytest.raises(RuntimeError):
        LogisticDescriptorModel().predict(["KKKK"])


class Counting(Predictor):
    name, version = "counting", "9"
    calls = 0

    def predict(self, sequences):
        Counting.calls += 1
        return {s: 0.25 for s in sequences}


def test_cache_avoids_recomputation_and_persists(tmp_path):
    path = str(tmp_path / "c" / "cache.json")
    Counting.calls = 0
    p = CachedPredictor(Counting(), path)
    assert p.predict(["KKKK", "LLLL"]) == {"KKKK": 0.25, "LLLL": 0.25}
    p.predict(["KKKK"])
    assert Counting.calls == 1
    again = CachedPredictor(Counting(), path)  # fresh object reads the file
    again.predict(["LLLL"])
    assert Counting.calls == 1
    assert json.load(open(path))  # valid JSON on disk


def test_parse_macrel_real_layout_is_keyed_by_sequence():
    table = external.parse_macrel_prediction(MOCK_MACREL)
    assert table["GIGKFLHSAKKFGKAFVGEIMNS"] == {"amp": 0.95, "haemolytic": 0.911}
    assert table["DDEEDDEEDDEEDDEEDDEE"] == {"amp": 0.436, "haemolytic": 0.069}  # non-AMP row kept
    assert "s0" not in table  # identifiers are arbitrary, never used as keys


def test_default_macrel_table_loses_non_amp_rows_and_is_reported(monkeypatch):
    """Regression for the --keep-negatives bug: a missing row must be an explicit error, not a KeyError."""
    runner = external.MacrelRunner()
    table = external.parse_macrel_prediction(MOCK_MACREL_DEFAULT)
    assert "DDEEDDEEDDEEDDEEDDEE" not in table
    seen = {}

    def fake_run(cmd, **kw):
        import os
        seen["cmd"] = cmd
        out = cmd[cmd.index("--output") + 1]
        os.makedirs(out)
        import gzip
        with gzip.open(os.path.join(out, "macrel.out.prediction.gz"), "wt") as fh:
            fh.write(MOCK_MACREL_DEFAULT)
        return type("P", (), {"returncode": 0, "stderr": "", "stdout": ""})()

    monkeypatch.setattr(external.shutil, "which", lambda c: "/usr/bin/macrel")
    monkeypatch.setattr(external.subprocess, "run", fake_run)
    with pytest.raises(ExternalToolError, match="no result for 1 of 2"):
        runner.run(["GIGKFLHSAKKFGKAFVGEIMNS", "DDEEDDEEDDEEDDEEDDEE"])
    assert "--keep-negatives" in seen["cmd"]


@pytest.mark.skipif(shutil.which("macrel") is None, reason="macrel is not installed here")
def test_live_macrel_returns_every_sequence_including_non_amps():
    seqs = ["GIGKFLHSAKKFGKAFVGEIMNS", "DDEEDDEEDDEEDDEEDDEE", "KRKR"]
    runner = external.MacrelRunner()
    act = external.MacrelPredictor(runner, "activity").predict(seqs)
    hem = external.MacrelPredictor(runner, "haemolysis").predict(seqs)
    assert set(act) == set(hem) == set(seqs)
    assert all(0.0 <= v <= 1.0 for v in list(act.values()) + list(hem.values()))
    assert act["GIGKFLHSAKKFGKAFVGEIMNS"] > act["DDEEDDEEDDEEDDEEDDEE"]
    assert runner.version() == "1.6.1" or runner.version() != "unknown"


@pytest.mark.parametrize("text", ["", "Access\tFoo\ns0\t1\n", "Access\tSequence\tAMP_probability\tHemolytic_probability\nS0\tAAA\tx\ty\n"])
def test_parse_macrel_rejects_unexpected_layouts(text):
    with pytest.raises(ExternalToolError):
        external.parse_macrel_prediction(text)


@pytest.mark.skipif(shutil.which("macrel") is not None, reason="macrel is installed here")
def test_missing_macrel_is_reported_not_fatal():
    runner = external.MacrelRunner()
    ok, reason = runner.available()
    assert not ok and "not found" in reason
    pred = external.MacrelPredictor(runner, "activity")
    with pytest.raises(ExternalToolError):
        pred.predict(["KKKKLLLL"])
