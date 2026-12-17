import pytest

from pepscout import detect

SETTINGS = {"fragment_min_len": 7, "fragment_max_len": 20, "missed_cleavages": 0, "required_unique_fragments": 2}


def test_tryptic_digest_basic_and_proline_rule():
    assert detect.tryptic_digest("AAAKBBBR".replace("B", "G")) == ["AAAK", "GGGR"]
    assert detect.tryptic_digest("AAAKPGGGRAA") == ["AAAKPGGGR", "AA"]
    assert detect.tryptic_digest("AAAA") == ["AAAA"]


def test_missed_cleavage_adds_joined_fragments():
    frags = detect.tryptic_digest("AAAKGGGRCCC", missed=1)
    assert "AAAKGGGR" in frags and "GGGRCCC" in frags and "AAAK" in frags


def test_candidate_fragments_length_filter():
    seq = "AAAKLLLLLLLKGGGGGGGGGGGGGGGGGGGGGGR"  # 4, 8 and 23 residue pieces
    assert detect.candidate_fragments(seq, 7, 20) == ["LLLLLLLK"]


def test_uniqueness_against_reference():
    assert detect.is_unique("LLLLLLLK", ["MKTAYIAKQR"]) is True
    assert detect.is_unique("TAYIAKQ", ["MKTAYIAKQR"]) is False


def test_il_are_treated_as_identical_by_default():
    ref = detect.ReferenceIndex(["MKTAYLAKQR"])           # contains L
    assert ref.contains("TAYIAKQ")                         # query has I
    strict = detect.ReferenceIndex(["MKTAYLAKQR"], treat_il_as_identical=False)
    assert not strict.contains("TAYIAKQ")


def test_fragments_do_not_match_across_protein_boundaries():
    ref = detect.ReferenceIndex(["AAAAK", "GGGGG"])
    assert not ref.contains("AAAKGGG")


def test_assess_with_and_without_reference():
    seq = "AAAAAAAKLLLLLLLR"                                # two 8-residue fragments
    unchecked = detect.assess(seq, SETTINGS, None)
    assert unchecked["uniqueness_checked"] is False and unchecked["score"] is None   # NA, not 0.5
    ref = detect.ReferenceIndex(["XXAAAAAAAKXX"])          # first fragment found
    checked = detect.assess(seq, SETTINGS, ref)
    assert checked["unique_fragments"] == ["LLLLLLLR"] and checked["score"] == pytest.approx(0.5)   # 1 of 2 required
    both = detect.assess(seq, SETTINGS, detect.ReferenceIndex(["XXXXXX"]))
    assert both["score"] == 1.0                              # two unique fragments: capped at 1


def test_no_fragments_gives_zero_score_when_checked():
    ref = detect.ReferenceIndex(["MKTAYLAKQR"])
    assert detect.assess("GGGGGGGGGGGG", {**SETTINGS, "fragment_min_len": 20}, ref)["score"] == 0.0
