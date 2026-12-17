import copy

import pytest
import yaml

from pepscout.config import (CONFIG_DIR, ConfigError, available_panels, deep_merge, load_config,
                             validate_config)


def test_panels_and_merge():
    assert available_panels() == ["ecoli", "klebsiella"]
    k, e = load_config("klebsiella"), load_config("ecoli")
    assert k["panel"] == "klebsiella" and e["panel"] == "ecoli"
    assert k["weights"] == e["weights"]  # inherited from base
    assert k.hash != e.hash


def test_hash_is_stable_and_sensitive_to_changes():
    assert load_config("klebsiella").hash == load_config("klebsiella").hash
    changed = load_config("klebsiella", overrides={"seed": 7})
    assert changed.hash != load_config("klebsiella").hash


def test_custom_config_path_and_unknown_panel(tmp_path):
    p = tmp_path / "mine.yaml"
    p.write_text(yaml.safe_dump({"panel": "mine", "label_cutoff_um": 8}))
    cfg = load_config(str(p))
    assert cfg["panel"] == "mine" and cfg["label_cutoff_um"] == 8
    with pytest.raises(ConfigError, match="unknown panel"):
        load_config("nonexistent")


def test_weights_normalise():
    w = load_config("klebsiella").normalised_weights()
    assert sum(w.values()) == pytest.approx(1.0)


def test_unconfirmed_lists_proposals():
    unc = load_config("klebsiella").unconfirmed()
    assert {"haemolysis_proxy", "detectability", "fusion", "producibility"} <= set(unc)
    assert "weights" not in unc  # decided by the science lead


@pytest.fixture
def base():
    return copy.deepcopy(load_config("klebsiella").data)


@pytest.mark.parametrize("mutate,msg", [
    (lambda d: d["weights"].pop("fate"), "weights must have exactly"),
    (lambda d: d["weights"].update(activity=-1), "non-negative"),
    (lambda d: d["filters"].update(length=[30, 12]), "filters.length"),
    (lambda d: d.update(filter_mode="maybe"), "filter_mode"),
    (lambda d: d["fusion"].update(recovery=1.5), "recovery"),
    (lambda d: d["predictors"].update(activity_primary="nope"), "activity_primary"),
    (lambda d: d.update(label_cutoff_um=0), "label_cutoff_um"),
    (lambda d: d["ranking"].update(shortlist_size=0), "shortlist_size"),
])
def test_invalid_configs_are_rejected_with_clear_messages(base, mutate, msg):
    mutate(base)
    with pytest.raises(ConfigError, match=msg):
        validate_config(base)


def test_rule_file_without_citation_blocks_loading(tmp_path):
    (tmp_path / "bad_rules.yaml").write_text(yaml.safe_dump({"enzymes": {"x": {"after": ["K"]}}}))
    (tmp_path / "p.yaml").write_text(yaml.safe_dump({"panel": "p", "protease_rules_file": "bad_rules.yaml"}))
    with pytest.raises(ConfigError, match="citation"):
        load_config(str(tmp_path / "p.yaml"))


def test_deep_merge_does_not_mutate():
    a, b = {"x": {"y": 1, "z": 2}}, {"x": {"y": 9}}
    assert deep_merge(a, b) == {"x": {"y": 9, "z": 2}} and a == {"x": {"y": 1, "z": 2}}


def test_shipped_files_exist():
    for name in ("base", "klebsiella", "ecoli", "protease_rules", "fate_rules"):
        assert (CONFIG_DIR / f"{name}.yaml").exists()
