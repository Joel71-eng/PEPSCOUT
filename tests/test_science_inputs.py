"""Tests for the science lead's decisions (science inputs PDF, December 2026)."""
import math
import random

import pytest

from pepscout import api, detect, features, liability, producibility, evaluate
from pepscout.benchmark import cutoff_sensitivity, operating_threshold, top_k_for
from pepscout.config import deep_merge, load_config, Config
from pepscout.datasets import heldout_actives
from pepscout.pipeline import active_objectives, check_filters
from pepscout.split import cluster_by_kmers
from pepscout import validate_haemolysis as vh

MAGAININ = "GIGKFLHSAKKFGKAFVGEIMNS"
CYCLIC = "GACKVGETCLGGKCNSPGCQCRWPACTGN"   # SYNTHETIC test string, not a real cyclotide


def cfg_with(panel="klebsiella", **over):
    base = load_config(panel)
    return Config(deep_merge(base.data, over), base.source, base.protease_rules, base.fate_rules, base.file_hashes)


# ---- A1 fate, A2 detectability, B weights
def test_weights_are_the_decided_set_and_sum_to_one():
    w = load_config("klebsiella")["weights"]
    assert w == {"activity": 0.37, "safety": 0.26, "producibility": 0.16, "gut_liability": 0.10,
                 "fate": 0.0, "detectability": 0.11}
    assert sum(w.values()) == pytest.approx(1.0)


def test_fate_and_detectability_are_excluded_and_weights_renormalised():
    r = api.screen_text("GIGKFLHSAKKFGKAFVGEIMNS\nKWKLFKKIEKVGQNIRDGIIKAGPAVAVVGQATQIAK", "klebsiella")
    assert active_objectives(r.cfg, False) == ["activity", "safety", "producibility", "gut_liability"]
    assert sum(r.weights_used.values()) == pytest.approx(1.0)
    assert r.weights_used["fate"] == 0 and r.weights_used["detectability"] == 0
    assert r.weights_used["activity"] == pytest.approx(0.37 / 0.89)
    assert all(row["obj_fate"] is None and row["obj_detectability"] is None for row in r.rows)
    assert all(row["fate_category"] == "not scored (no cited rules)" for row in r.rows)
    assert any("detectability is NA" in n for n in r.notes) and any("toxicity: not assessed" in n for n in r.notes)


def test_detectability_counts_when_a_proteome_is_supplied(tmp_path):
    fa = tmp_path / "ref.fasta"
    fa.write_text(">x\nMKTAYLAKQRMKTAYLAKQR\n")
    r = api.screen_text(MAGAININ, "klebsiella", reference_fastas=[str(fa)])
    assert "detectability" in active_objectives(r.cfg, True)
    assert r.rows[0]["obj_detectability"] is not None and r.weights_used["detectability"] > 0


def test_sensitivity_sets_match_the_approved_values():
    sets = load_config("klebsiella")["ranking"]["sensitivity_weight_sets"]
    assert sets["equal"]["activity"] == 0.20 and sets["activity_heavy"]["activity"] == 0.50
    assert sets["safety_heavy"]["safety"] == 0.45 and all(s["fate"] == 0 for s in sets.values())


# ---- A3 controls come from data
def test_builtin_library_has_no_memory_typed_controls():
    from pepscout.example import PACKAGED_LIBRARY
    text = PACKAGED_LIBRARY.read_text()
    for name in ("LL37", "melittin", "indolicidin", "cecropinA", "kalataB1"):
        assert name not in text
    assert features.molecular_weight(MAGAININ) == pytest.approx(2466.93, abs=0.05)


def test_heldout_actives_come_from_the_data():
    rng = random.Random(3)
    rows = []
    for i in range(60):
        s = "".join(rng.choice("KRLAGVIFW") for _ in range(15))
        rows.append((f"ACC{i:03d}", s, i % 2))
    ctl = heldout_actives(rows, load_config("klebsiella"), 3)
    assert 0 < len(ctl) <= 3 and all(c.role == "positive_control" for c in ctl)
    assert all("accession ACC" in c.source for c in ctl)
    assert all(dict((i, y) for i, _, y in rows)[c.id[4:]] == 1 for c in ctl)
    assert heldout_actives(rows, load_config("klebsiella"), 0) == []


def test_heldout_actives_are_distinct_sequences():
    # strain records of one peptide repeat the sequence: it must be offered as a control only once
    rng = random.Random(5)
    base = ["".join(rng.choice("KRLAGVIFW") for _ in range(15)) for _ in range(40)]
    rows = [(f"P{i:02d}", s, 1) for i, s in enumerate(base)] + [(f"P{i:02d}_dup", s, 1) for i, s in enumerate(base)]
    ctl = heldout_actives(rows, load_config("klebsiella"), 30)
    seqs = [c.sequence for c in ctl]
    assert len(seqs) == len(set(seqs)) and seqs


# ---- A4 chymotrypsin
def test_chymotrypsin_w_flag_defaults_off_and_adds_sites_when_on():
    off, on = load_config("klebsiella"), cfg_with(liability={"chymotrypsin_include_W": True})
    assert off["liability"]["chymotrypsin_include_W"] is False
    assert liability.cut_sites("AAWAA", "chymotrypsin", off.protease_rules) == []
    assert liability.cut_sites("AAWAA", "chymotrypsin", liability.with_chymotrypsin_w(off.protease_rules)) == [2]
    assert liability.cut_sites("AAWAA", "chymotrypsin", load_config("klebsiella", {"liability": {"chymotrypsin_include_W": True}}).protease_rules) == [2]
    assert on["liability"]["chymotrypsin_include_W"] is True


def test_sensitivity_table_reports_both_chymotrypsin_settings_and_cyclic_multipliers(tmp_path):
    r = api.screen_text(f"{MAGAININ}\n{CYCLIC}", "klebsiella")
    assert "chymotrypsin_with_W" in r.sensitivity_sets
    assert all(f"rank_{n}" in r.rows[0] for n in r.sensitivity_sets)


# ---- A5 processing protease motifs
def test_sumo_default_has_no_motif_but_peptide_cannot_start_with_proline():
    c = load_config("klebsiella")
    assert c["producibility"]["processing_protease"] == "sumo"
    assert producibility.assess("GIGKFLHSAKKFGKAFVGEIMNS", c)["sub"]["motifs"] == 1.0
    assert producibility.assess("PIGKFLHSAKKFGKAFVGEIMNS", c)["sub"]["motifs"] == 0.0


def test_optional_protease_sets_are_selected_by_config():
    seq = "KKENLYFQGKKLLKKLLKK"
    assert producibility.assess(seq, load_config("klebsiella"))["sub"]["motifs"] == 1.0
    tev = cfg_with(producibility={"processing_protease": "tev"})
    assert producibility.assess(seq, tev)["sub"]["motifs"] == 0.0
    assert producibility.assess("KKAADDDDKLLKKLL", cfg_with(producibility={"processing_protease": "enterokinase"}))["sub"]["motifs"] == 0.0
    assert producibility.assess("KKAAIDGRLLKKLL", cfg_with(producibility={"processing_protease": "factor_xa"}))["sub"]["motifs"] == 0.0


# ---- B filters, cyclic profile
def test_cyclic_profile_keeps_the_cyclotide_test_case():
    c = load_config("klebsiella")
    d = features.describe(CYCLIC)
    assert check_filters(CYCLIC, d, c["filters"]) != []                          # linear window would remove it
    assert check_filters(CYCLIC, d, c["filters"], True, c["filters_cyclic"]) == []
    assert check_filters("C" * 7 + "G" * 20, features.describe("C" * 7 + "G" * 20), c["filters"], True, c["filters_cyclic"])


def test_cyclic_cysteines_flag_oxidative_folding_not_a_penalty():
    c = load_config("klebsiella")
    assert producibility.assess(CYCLIC, c, True)["sub"]["cysteines"] == 1.0
    assert producibility.assess(CYCLIC, c, False)["sub"]["cysteines"] < 1.0
    assert producibility.assess(CYCLIC, c, True)["oxidative_folding"] is True
    r = api.screen_text("GIGKFLHSAKKFGKAFVGEIMNS", "klebsiella")
    assert r.rows[0]["needs_oxidative_folding"] is False


def test_failing_filters_are_counted_and_kept_in_the_table():
    r = api.screen_text("AAAAAAAAAAAAAAAA\nGIGKFLHSAKKFGKAFVGEIMNS", "klebsiella")
    assert r.provenance["counts"]["fail_filters"] >= 1 and len(r.rows) == 2
    assert any("soft flags" in n for n in r.notes)


# ---- B gut, cost, benchmark
def test_cost_scenarios_reproduce_the_documented_example_and_cover_every_combination():
    rows = producibility.cost_scenarios(2500, 11500, [0.06, 0.5, 1.0], [0.3, 0.5, 0.7], [50, 100, 500], 7)
    assert len(rows) == 27
    pick = lambda t, d: next(x for x in rows if x["titre_g_per_l"] == t and x["recovery"] == 0.5 and x["dose_mg_day"] == d)
    assert pick(0.06, 100)["litres_per_course"] == pytest.approx(130.7, abs=0.1)
    assert pick(1.0, 100)["litres_per_course"] == pytest.approx(7.84, abs=0.01)


def test_top_k_and_operating_threshold_rules():
    assert top_k_for(150, 20) == 15 and top_k_for(199, 20) == 20 and top_k_for(500, 20) == 20
    assert operating_threshold([0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0], 0.9) == 1.0
    assert operating_threshold([], 0.9) == 0.5


def test_cluster_bootstrap_is_wider_than_peptide_bootstrap_for_correlated_data():
    rng = random.Random(5)
    y, s, g = [], [], []
    for c in range(12):                      # 12 clusters of 10 near-identical peptides
        label, score = c % 2, rng.random()
        for _ in range(10):
            y.append(label)
            s.append(score + rng.random() * 0.01)
            g.append(c)
    _, lo_p, hi_p = evaluate.bootstrap_ci(evaluate.auroc, y, s, 300, 1)
    _, lo_c, hi_c = evaluate.cluster_bootstrap_ci(evaluate.auroc, y, s, g, 300, 1)
    assert (hi_c - lo_c) > (hi_p - lo_p)


def test_cutoff_sensitivity_changes_the_balance(tmp_path):
    raw = tmp_path / "raw.csv"
    rows = ["sequence,organism,strain,mic_value,unit,source_db,retrieval_date,licence,modifications,cyclic"]
    for i, mic in enumerate([4, 6, 12, 20, 30, 40]):
        seq = "KLLK" * 3 + "AGV"[i % 3] * (i + 1) + "K"
        rows.append(f"{seq},Klebsiella pneumoniae,s,{mic},uM,DB,2026-01-01,x,,no")
    raw.write_text("\n".join(rows) + "\n")
    out = cutoff_sensitivity(raw, load_config("klebsiella"), tmp_path)
    assert [r["cutoff_um"] for r in out] == [8, 16, 32]
    assert out[0]["active"] < out[1]["active"] < out[2]["active"]


# ---- B ranking: clustering on known families
def test_clustering_groups_variants_without_merging_unrelated_families():
    rng = random.Random(11)
    aa = "ACDEFGHIKLMNPQRSTVWY"
    seqs, family = {}, {}
    for f in range(10):
        base = "".join(rng.choice(aa) for _ in range(24))
        for v in range(4):
            s = list(base)
            s[rng.randrange(24)] = rng.choice(aa)   # one substitution
            seqs[f"f{f}v{v}"] = "".join(s)
            family[f"f{f}v{v}"] = f
    clusters = cluster_by_kmers(seqs, 3, 0.5)
    assert all(len({family[i] for i in c}) == 1 for c in clusters)       # no two families merged
    assert len(clusters) == 10                                           # each family stays whole


# ---- A7 haemolysis validation
def test_magainin_moment_sits_near_the_top_of_the_proxy_ramp():
    assert features.hydrophobic_moment(MAGAININ) == pytest.approx(1.46, abs=0.01)


def test_spearman_and_validation_tool():
    assert vh.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert vh.spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)
    assert math.isnan(vh.spearman([1, 1, 1], [1, 2, 3]))
    rng = random.Random(2)
    rows = []
    for i in range(40):
        s = "".join(rng.choice("KRLAGVIFWDE") for _ in range(16))
        rows.append((f"p{i}", s, vh.HaemolysisProxy().predict([s])[s] * 100))   # perfectly proxy-like "measurements"
    assert vh.proxy_correlation(rows) == pytest.approx(1.0)
    rep = vh.recalibrate(rows, load_config("klebsiella"))
    assert rep["n_train"] + rep["n_test"] == 40 and "note" in rep


# ---- A6 toxicity is never "safe"
def test_toxicity_column_is_present_and_blank():
    r = api.screen_text(MAGAININ, "klebsiella")
    assert "pred_toxicity" in r.columns and r.rows[0]["pred_toxicity"] is None
