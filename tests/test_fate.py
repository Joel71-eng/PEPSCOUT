import pytest

from pepscout import fate
from pepscout.messages import FATE_SENTENCE

SETTINGS = {
    "favourable_net_min": 1, "unfavourable_net_max": -1,
    "scores": {"favourable": 1.0, "neutral": 0.5, "unfavourable": 0.0},
    "photosensitive_residues": ["W", "Y"],
}


def rules(*items):
    return fate.rules_from_dicts(list(items))


def test_rule_without_source_is_refused():
    with pytest.raises(fate.RuleError, match="source"):
        rules({"id": "x", "pattern": "K", "effect": 1, "source": "", "confidence": "low"})


def test_missing_source_key_is_refused():
    with pytest.raises(fate.RuleError, match="source"):
        rules({"id": "x", "pattern": "K", "effect": 1, "confidence": "low"})


@pytest.mark.parametrize("bad", [
    {"effect": 2}, {"confidence": "certain"}, {"pattern": "("}, {"id": ""},
])
def test_other_malformed_rules_refused(bad):
    item = {"id": "x", "pattern": "K", "effect": 1, "source": "paper", "confidence": "low", **bad}
    with pytest.raises(fate.RuleError):
        rules(item)


def test_duplicate_rule_ids_refused():
    item = {"id": "x", "pattern": "K", "effect": 1, "source": "paper", "confidence": "low"}
    with pytest.raises(fate.RuleError, match="duplicate"):
        rules(item, item)


def test_overlapping_matches_are_counted():
    assert fate.count_matches("KKKK", "KK") == 3


def test_categories_and_statement():
    labile = rules({"id": "a", "pattern": "KK", "effect": 1, "source": "paper A", "confidence": "low"})
    prot = rules({"id": "b", "pattern": "PP", "effect": -1, "source": "paper B", "confidence": "low"})
    res = fate.assess("AKKA", labile, SETTINGS)
    assert res["category"] == "favourable" and res["score"] == 1.0
    assert res["statement"] == FATE_SENTENCE
    assert fate.assess("APPA", prot, SETTINGS)["category"] == "unfavourable"
    assert fate.assess("AAAA", labile + prot, SETTINGS)["category"] == "neutral"


def test_no_rules_means_not_scored_never_neutral():
    res = fate.assess("KKKKWWYY", [], SETTINGS)
    assert res["category"] == fate.NOT_SCORED and res["score"] is None and res["n_rules"] == 0
    assert res["photosensitive_residues"] == 4


def test_shipped_rule_file_is_empty_on_purpose():
    from pepscout.config import CONFIG_DIR
    assert fate.load_rules(CONFIG_DIR / "fate_rules.yaml") == []
