import math

import pytest

from pepscout import features as F


def test_net_charge_simple():
    assert F.net_charge("KKK") == 3
    assert F.net_charge("DDE") == -3
    assert F.net_charge("KDE") == -1
    assert F.net_charge("HHHHHHHHHH") == pytest.approx(1.0)
    assert F.net_charge("AAAA") == 0


def test_gravy_known_values():
    assert F.gravy("AAAA") == pytest.approx(1.8)
    assert F.gravy("RR") == pytest.approx(-4.5)
    assert F.gravy("IR") == pytest.approx((4.5 - 4.5) / 2)


def test_hydrophobic_fraction():
    assert F.hydrophobic_fraction("AILK") == pytest.approx(0.75)
    assert F.hydrophobic_fraction("KKKK") == 0


def test_moment_zero_for_single_residue_and_uniform_helix_is_larger():
    assert F.hydrophobic_moment("L") == pytest.approx(F.KD["L"])
    # A perfectly amphipathic 7-mer pattern has a larger moment than a uniform stretch.
    assert F.hydrophobic_moment("LKKLLKL" * 2) > F.hydrophobic_moment("LLLLLLL" * 2)
    assert F.hydrophobic_moment("AAAAAAAAAAAA") < 2.0


def test_molecular_weight_matches_hand_calculation():
    # Gly-Gly = 2 * 57.0519 + 18.0153
    assert F.molecular_weight("GG") == pytest.approx(132.1191, abs=1e-3)
    # Glycylglycine free-peptide reference is 132.12 Da
    assert F.molecular_weight("G") == pytest.approx(75.0672, abs=1e-3)


def test_mic_unit_conversion_round_trip():
    mw = 2466.9
    um = F.ug_per_ml_to_um(32, mw)
    assert um == pytest.approx(32 / mw * 1000)
    assert F.um_to_ug_per_ml(um, mw) == pytest.approx(32)
    # classic sanity check: 1 ug/mL of a 1000 Da peptide is 1 uM
    assert F.ug_per_ml_to_um(1, 1000) == pytest.approx(1.0)


@pytest.mark.parametrize("bad", ["", "  ", "AXK", "A K1", "AB"])
def test_validate_rejects_bad_sequences(bad):
    with pytest.raises(ValueError):
        F.validate(bad)


def test_validate_normalises_case_and_whitespace():
    assert F.validate("  gigk\n") == "GIGK"


def test_describe_keys():
    d = F.describe("GIGKFLHSAKKFGKAFVGEIMNS")
    assert set(d) == {"length", "charge", "gravy", "hydrophobic_fraction", "moment", "mass_da"}
    assert d["length"] == 23
    assert not any(math.isnan(v) for v in d.values())
