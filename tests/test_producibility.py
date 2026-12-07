import pytest

from pepscout import producibility as P

LEN = {"full_min": 12, "full_max": 30, "zero_below": 6, "zero_above": 50}


def test_length_score_shape():
    assert P.length_score(20, LEN) == 1.0
    assert P.length_score(12, LEN) == 1.0 and P.length_score(30, LEN) == 1.0
    assert P.length_score(6, LEN) == 0.0 and P.length_score(50, LEN) == 0.0
    assert P.length_score(9, LEN) == pytest.approx(0.5)
    assert P.length_score(40, LEN) == pytest.approx(0.5)


def test_cysteine_penalty_floors_at_zero():
    assert P.cysteine_score("AAAA", 0.25) == 1.0
    assert P.cysteine_score("ACAC", 0.25) == 0.5
    assert P.cysteine_score("CCCCCC", 0.25) == 0.0


def test_hydrophobicity_ramp():
    p = {"full_max": 0.5, "zero_at": 0.7}
    assert P.hydrophobicity_score(0.4, p) == 1.0
    assert P.hydrophobicity_score(0.6, p) == pytest.approx(0.5)
    assert P.hydrophobicity_score(0.8, p) == 0.0


def test_motif_score_uses_configured_regex_only():
    assert P.motif_score("AAKAA", []) == 1.0
    assert P.motif_score("AAIEGRAA", [r"IEGR"]) == 0.0


def test_litres_per_course_worked_example():
    # peptide 2000 Da on 11500 Da carrier: fraction 0.148148; 1 g/L * 1000 * 0.5 recovery
    # => 74.07 mg/L; a 700 mg course needs about 9.45 L.
    litres = P.litres_per_course(2000, 11500, 1.0, 0.5, 100, 7)
    assert litres == pytest.approx(700 / (2000 / 13500 * 1000 * 0.5), rel=1e-9)
    assert litres == pytest.approx(9.45, abs=0.01)


def test_litres_per_course_matches_the_manuals_worked_example():
    # Manual 10.4: 2.5 kDa peptide, 11.5 kDa carrier, 1 g/L titre, 50% recovery
    # -> about 89 mg peptide per litre; a 700 mg course needs about 7.8 L.
    mg_per_l = 2500 / (2500 + 11500) * 1.0 * 1000 * 0.5
    assert mg_per_l == pytest.approx(89.3, abs=0.1)
    assert P.litres_per_course(2500, 11500, 1.0, 0.5, 100, 7) == pytest.approx(7.84, abs=0.01)
    # a ten times larger dose needs ten times the culture ("about 78 litres")
    assert P.litres_per_course(2500, 11500, 1.0, 0.5, 1000, 7) == pytest.approx(78.4, abs=0.1)


def test_assess_returns_bounded_scores(cfg):
    res = P.assess("GIGKFLHSAKKFGKAFVGEIMNS", cfg)
    assert 0 <= res["score"] <= 1
    assert set(res["sub"]) == {"length", "cysteines", "hydrophobicity", "motifs", "fusion"}
    assert all(0 <= v <= 1 for v in res["sub"].values())
    assert res["litres_per_course"] > 0
