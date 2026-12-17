"""Configuration loading, validation, hashing.

Anything that is a scientific choice lives in YAML with a citation, not in code.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from . import fate as fate_mod
from . import liability as liability_mod

CONFIG_DIR = Path(__file__).parent / "configs"
WEIGHT_KEYS = ("activity", "safety", "producibility", "gut_liability", "fate", "detectability")
SCIENCE_KEYS = (
    "label_cutoff_um", "filters", "weights", "fusion", "dosing", "producibility",
    "liability", "haemolysis_proxy", "detectability", "fate",
)


class ConfigError(ValueError):
    """Raised when a config file is missing, malformed or inconsistent."""


def deep_merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for key, val in (override or {}).items():
        if isinstance(val, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], val)
        else:
            out[key] = copy.deepcopy(val)
    return out


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class Config:
    """Merged configuration plus the loaded rule files. Read-only by convention."""

    def __init__(self, data: Dict[str, Any], source: str, protease_rules: dict,
                 fate_rules: list, file_hashes: Dict[str, str]):
        self.data = data
        self.source = source
        self.protease_rules = protease_rules
        self.fate_rules = fate_rules
        self.file_hashes = file_hashes

    def __getitem__(self, key: str):
        return self.data[key]

    def get(self, dotted: str, default=None):
        node: Any = self.data
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    @property
    def hash(self) -> str:
        payload = json.dumps(
            {"config": self.data, "files": self.file_hashes}, sort_keys=True, default=str
        ).encode()
        return _sha256_bytes(payload)

    def normalised_weights(self) -> Dict[str, float]:
        w = self.data["weights"]
        total = sum(w[k] for k in WEIGHT_KEYS)
        return {k: w[k] / total for k in WEIGHT_KEYS}

    def unconfirmed(self) -> List[str]:
        """Scientific settings whose citation is missing or still a PROPOSAL."""
        cites = self.data.get("citations") or {}
        out = []
        for key in SCIENCE_KEYS:
            text = str(cites.get(key) or "").strip()
            if not text:
                out.append(f"{key} (no citation)")
            elif text.upper().startswith("PROPOSAL") or "VERIFY" in text.upper():
                out.append(key)
        return out


def _range(name: str, value, errors: List[str]) -> None:
    ok = isinstance(value, (list, tuple)) and len(value) == 2 and all(
        isinstance(x, (int, float)) and not isinstance(x, bool) for x in value
    )
    if not ok or value[0] > value[1]:
        errors.append(f"{name} must be [low, high] with low <= high, got {value!r}")


def validate_config(d: Dict[str, Any]) -> None:
    errors: List[str] = []
    w = d.get("weights") or {}
    if set(w) != set(WEIGHT_KEYS):
        errors.append(f"weights must have exactly the keys {list(WEIGHT_KEYS)}")
    else:
        if any((not isinstance(w[k], (int, float))) or w[k] < 0 for k in WEIGHT_KEYS):
            errors.append("weights must be non-negative numbers")
        elif sum(w[k] for k in WEIGHT_KEYS) <= 0:
            errors.append("weights must not all be zero")
    for name in ("length", "charge", "hydrophobic_fraction"):
        _range(f"filters.{name}", (d.get("filters") or {}).get(name), errors)
    _range("haemolysis_proxy.hydrophobic_fraction", (d.get("haemolysis_proxy") or {}).get("hydrophobic_fraction"), errors)
    _range("haemolysis_proxy.moment", (d.get("haemolysis_proxy") or {}).get("moment"), errors)
    if not (isinstance(d.get("label_cutoff_um"), (int, float)) and d["label_cutoff_um"] > 0):
        errors.append("label_cutoff_um must be a positive number")
    if d.get("filter_mode") not in ("flag", "exclude"):
        errors.append("filter_mode must be 'flag' or 'exclude'")
    fusion = d.get("fusion") or {}
    if not fusion.get("carrier_mw_da", 0) > 0 or not fusion.get("titre_g_per_l", 0) > 0:
        errors.append("fusion.carrier_mw_da and fusion.titre_g_per_l must be positive")
    if not 0 < fusion.get("recovery", 0) <= 1:
        errors.append("fusion.recovery must be in (0, 1]")
    dosing = d.get("dosing") or {}
    if not dosing.get("dose_mg_day", 0) > 0 or not dosing.get("days", 0) > 0:
        errors.append("dosing.dose_mg_day and dosing.days must be positive")
    cap = (d.get("liability") or {}).get("scale_cap_sites_per_residue", 0)
    if not cap > 0:
        errors.append("liability.scale_cap_sites_per_residue must be positive")
    pr = d.get("predictors") or {}
    if pr.get("activity_primary") not in (pr.get("activity") or []):
        errors.append("predictors.activity_primary must appear in predictors.activity")
    rk = d.get("ranking") or {}
    if not isinstance(rk.get("shortlist_size"), int) or rk["shortlist_size"] < 1:
        errors.append("ranking.shortlist_size must be a positive integer")
    if not isinstance(rk.get("max_per_cluster"), int) or rk["max_per_cluster"] < 1:
        errors.append("ranking.max_per_cluster must be a positive integer")
    for name, ws in (rk.get("sensitivity_weight_sets") or {}).items():
        if set(ws) != set(WEIGHT_KEYS) or sum(ws.values()) <= 0:
            errors.append(f"ranking.sensitivity_weight_sets.{name} needs all weight keys and a positive sum")
    if errors:
        raise ConfigError("invalid configuration:\n  - " + "\n  - ".join(errors))


def available_panels() -> List[str]:
    return sorted(p.stem for p in CONFIG_DIR.glob("*.yaml")
                  if p.stem not in ("base", "protease_rules", "fate_rules"))


def _read_yaml(path: Path) -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
    except FileNotFoundError as exc:
        raise ConfigError(f"config file not found: {path}") from exc
    except yaml.YAMLError as exc:
        raise ConfigError(f"cannot parse {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{path}: top level must be a mapping")
    return data


def load_config(panel: Optional[str] = None, overrides: Optional[dict] = None) -> Config:
    """Load ``base.yaml`` then merge a packaged panel name or a path to a YAML file."""
    base_path = CONFIG_DIR / "base.yaml"
    data = _read_yaml(base_path)
    hashes = {"base.yaml": sha256_file(base_path)}
    source, search_dir = "base", CONFIG_DIR
    if panel:
        candidate = CONFIG_DIR / f"{panel}.yaml"
        path = candidate if candidate.exists() else Path(panel)
        if not path.exists():
            raise ConfigError(f"unknown panel or config file {panel!r}; packaged panels: {available_panels()}")
        data = deep_merge(data, _read_yaml(path))
        hashes[path.name] = sha256_file(path)
        source, search_dir = str(path), path.parent
    if overrides:
        data = deep_merge(data, overrides)

    def resolve(name: str) -> Path:
        for folder in (search_dir, CONFIG_DIR):
            if (folder / name).exists():
                return folder / name
        raise ConfigError(f"rule file {name!r} not found next to the config or in {CONFIG_DIR}")

    validate_config(data)
    try:
        protease_path = resolve(data["protease_rules_file"])
        fate_path = resolve(data["fate_rules_file"])
        protease_rules = liability_mod.load_rules(protease_path)
        fate_rules = fate_mod.load_rules(fate_path)
    except (liability_mod.RuleError, fate_mod.RuleError) as exc:
        raise ConfigError(str(exc)) from exc
    if (data.get("liability") or {}).get("chymotrypsin_include_W"):
        protease_rules = liability_mod.with_chymotrypsin_w(protease_rules)
    hashes[protease_path.name] = sha256_file(protease_path)
    hashes[fate_path.name] = sha256_file(fate_path)
    return Config(data, source, protease_rules, fate_rules, hashes)
