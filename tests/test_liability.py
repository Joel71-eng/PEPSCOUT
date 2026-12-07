import pytest
import yaml

from pepscout import liability as L
from pepscout.config import CONFIG_DIR


def test_trypsin_cuts_after_k_and_r_but_not_before_proline():
    assert L.cut_sites("AAKAA", "trypsin") == [2]
    assert L.cut_sites("AARAA", "trypsin") == [2]
    assert L.cut_sites("AAKPA", "trypsin") == []
    assert L.cut_sites("AAAAK", "trypsin") == []  # C-terminal residue has no bond after it


def test_chymotrypsin_follows_the_sourced_statement_f_and_y_only():
    assert L.cut_sites("AAFAA", "chymotrypsin") == [2]
    assert L.cut_sites("AAYAA", "chymotrypsin") == [2]
    # W is a documented simplification in the manual's starter code, not a sourced rule; see the YAML comment.
    assert L.cut_sites("AAWAA", "chymotrypsin") == []


def test_map_length_marks_and_overlap():
    m = L.liability_map("AKFAKA")
    assert len(m) == 6
    assert m == ".TC.T."
    assert L.liability_map("AAAA") == "...."


def test_liability_score_is_sites_per_residue():
    assert L.liability_score("KAKA") == pytest.approx(2 / 4)
    assert L.liability_score("AAAA") == 0


def test_shipped_rule_file_matches_builtin_defaults():
    rules = L.load_rules(CONFIG_DIR / "protease_rules.yaml")
    assert set(rules) == set(L.DEFAULT_RULES)
    for name, rule in rules.items():
        assert rule["after"] == L.DEFAULT_RULES[name]["after"]
        assert rule["blocked_by_next"] == L.DEFAULT_RULES[name]["blocked_by_next"]


def test_rule_without_citation_is_refused(tmp_path):
    p = tmp_path / "r.yaml"
    p.write_text(yaml.safe_dump({"enzymes": {"elastase": {"after": ["A"]}}}))
    with pytest.raises(L.RuleError, match="citation"):
        L.load_rules(p)


def test_extra_enzyme_is_usable_from_yaml(tmp_path):
    p = tmp_path / "r.yaml"
    p.write_text(yaml.safe_dump({"enzymes": {"elastase": {"after": ["A"], "citation": "test source"}}}))
    rules = L.load_rules(p)
    assert L.cut_sites("GAG", "elastase", rules) == [1]
