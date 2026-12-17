"""Environmental-fate DESIGN FLAG: a configurable, citation-enforcing rule engine.

What it can say: configured, cited patterns are present, and how many.
What it cannot say: whether a peptide will degrade in a pit latrine, a river
or a gut. Real degradation depends on enzymes, light, temperature and matrix
that this software never observes.

No rules ship with the package. Patterns must come from the literature via the
science lead; this module refuses to load a rule without a source.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

import yaml

from .features import validate
from .messages import FATE_SENTENCE

CONFIDENCE_LEVELS = ("low", "medium", "high")
NOT_SCORED = "not scored (no cited rules)"


class RuleError(ValueError):
    """Raised when a fate rule is malformed or has no source."""


@dataclass(frozen=True)
class FateRule:
    id: str
    pattern: str
    effect: int  # +1 = labile (favourable for environmental breakdown), -1 = protective
    source: str
    confidence: str
    note: str = ""

    def __post_init__(self) -> None:
        if not (self.id and str(self.id).strip()):
            raise RuleError("fate rule has no id")
        if not (self.source and str(self.source).strip()):
            raise RuleError(f"fate rule {self.id!r} has no source; refusing to load. Do not invent patterns.")
        if self.effect not in (1, -1):
            raise RuleError(f"fate rule {self.id!r}: effect must be +1 (labile) or -1 (protective)")
        if self.confidence not in CONFIDENCE_LEVELS:
            raise RuleError(f"fate rule {self.id!r}: confidence must be one of {CONFIDENCE_LEVELS}")
        try:
            re.compile(self.pattern)
        except re.error as exc:
            raise RuleError(f"fate rule {self.id!r}: invalid regex {self.pattern!r}: {exc}") from exc


def rules_from_dicts(items) -> List[FateRule]:
    rules, seen = [], set()
    for item in items or []:
        if not isinstance(item, dict):
            raise RuleError("each fate rule must be a mapping")
        rule = FateRule(
            id=str(item.get("id", "")),
            pattern=str(item.get("pattern", "")),
            effect=int(item.get("effect", 0)),
            source=str(item.get("source") or ""),
            confidence=str(item.get("confidence", "")),
            note=str(item.get("note") or ""),
        )
        if rule.id in seen:
            raise RuleError(f"duplicate fate rule id {rule.id!r}")
        seen.add(rule.id)
        rules.append(rule)
    return rules


def load_rules(path) -> List[FateRule]:
    with open(Path(path), encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    return rules_from_dicts(data.get("rules"))


def count_matches(seq: str, pattern: str) -> int:
    """Count (possibly overlapping) matches of a regex in a sequence."""
    return len(re.findall(f"(?=(?:{pattern}))", seq))


def assess(seq: str, rules: List[FateRule], settings: dict) -> dict:
    """Return counts per rule, a category and the fixed disclaimer sentence.

    ``settings`` comes from the config's ``fate`` block:
    favourable_net_min, unfavourable_net_max, scores, photosensitive_residues.
    """
    s = validate(seq)
    hits: Dict[str, int] = {}
    labile = protective = 0
    for rule in rules:
        n = count_matches(s, rule.pattern)
        if n:
            hits[rule.id] = n
        if rule.effect > 0:
            labile += n
        else:
            protective += n
    net = labile - protective
    if not rules:
        category = NOT_SCORED  # no cited rules: the fate objective is not scored, not "neutral"
    elif net >= settings["favourable_net_min"]:
        category = "favourable"
    elif net <= settings["unfavourable_net_max"]:
        category = "unfavourable"
    else:
        category = "neutral"
    photo = set(settings.get("photosensitive_residues", []))
    return {
        "category": category,
        "score": None if category == NOT_SCORED else float(settings["scores"][category]),
        "labile_hits": labile,
        "protective_hits": protective,
        "rule_hits": hits,
        "n_rules": len(rules),
        "photosensitive_residues": sum(a in photo for a in s),
        "statement": FATE_SENTENCE,
    }
