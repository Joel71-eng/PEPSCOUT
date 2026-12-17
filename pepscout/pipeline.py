"""The screening pipeline: records in, scored and ranked rows out.

Data flow (manual Part 8.2)::

    records -> features -> predictors -> gut liability -> producibility
            -> fate flag -> detectable fragments -> ranking -> rows

Every value in a row is computed or predicted. None is a measurement.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence

from . import detect, features, fate, liability, producibility, provenance, ranking
from .config import WEIGHT_KEYS, Config
from .messages import NOT_AVAILABLE
from .predictors import Predictor, build_predictors
from .seqio import Issue, Record
from .split import cluster_by_kmers

OBJECTIVES = WEIGHT_KEYS  # activity, safety, producibility, gut_liability, fate, detectability

BASE_COLUMNS = [
    "id", "rank", "shortlist", "pareto", "passes_filters", "filter_notes", "needs_oxidative_folding", "sequence", "length",
    "mass_da", "charge", "hydrophobic_fraction", "moment", "gravy", "cyclic", "role", "organism",
    "provenance_tag",
]
TAIL_COLUMNS = [
    "liability_score", "liability_map", "gut_score", "producibility", "prod_length",
    "prod_cysteines", "prod_hydrophobicity", "prod_motifs", "prod_fusion", "litres_per_course",
    "fate_category", "fate_labile_hits", "fate_protective_hits", "fate_photosensitive_residues",
    "detect_fragments", "detect_unique_fragments", "detect_uniqueness_checked",
    "obj_activity", "obj_safety", "obj_producibility", "obj_gut_liability", "obj_fate",
    "obj_detectability", "weighted_score", "cluster",
]


@dataclass
class ScreenResult:
    rows: List[dict]
    columns: List[str]
    issues: List[Issue]
    notes: List[str]
    cfg: Config
    provenance: dict
    predictor_info: List[dict]
    shortlist: List[str]
    pareto: List[str]
    weights_used: Dict[str, float]
    sensitivity_sets: List[str] = field(default_factory=list)


def _clip01(x: float) -> float:
    return max(0.0, min(1.0, x))


def check_filters(seq: str, desc: dict, filters: dict, cyclic: bool = False,
                  cyclic_filters: Optional[dict] = None) -> List[str]:
    """Human-readable reasons a peptide fails the configured property filters.

    Cyclic peptides use the separate cyclic profile (``filters_cyclic``) when one is configured.
    A range set to null in a profile is not applied.
    """
    profile = cyclic_filters if (cyclic and cyclic_filters) else filters
    label_profile = " (cyclic profile)" if profile is not filters else ""
    reasons = []
    for key, label in (("length", "length"), ("charge", "charge"),
                       ("hydrophobic_fraction", "hydrophobic fraction")):
        rng = profile.get(key)
        if rng is None:
            continue
        lo, hi = rng
        if not lo <= desc[key] <= hi:
            reasons.append(f"{label} {desc[key]} outside [{lo}, {hi}]{label_profile}")
    bad = sorted(set(seq) & set(profile.get("forbid_residues") or []))
    if bad:
        reasons.append(f"contains forbidden residue(s) {bad}")
    max_c = profile.get("max_cysteines")
    if max_c is not None and seq.count("C") > max_c:
        reasons.append(f"{seq.count('C')} cysteines exceed the cyclic limit of {max_c}")
    return reasons


def active_objectives(cfg: Config, has_reference: bool) -> List[str]:
    """Objectives that count in the ranking.

    Fate counts only if cited rules are loaded and its weight is above 0; detectability only
    if a reference proteome was supplied (otherwise it is NA). The rest are renormalised.
    """
    w = cfg["weights"]
    out = []
    for k in OBJECTIVES:
        if w[k] <= 0:
            continue
        if k == "fate" and not cfg.fate_rules:
            continue
        if k == "detectability" and not has_reference:
            continue
        out.append(k)
    return out


def _run_predictors(preds: Dict[str, List[Predictor]], sequences: List[str], notes: List[str]):
    """Run every predictor; a missing or crashing tool marks its column unavailable, never aborts."""
    values: Dict[str, Dict[str, Dict[str, float]]] = {t: {} for t in preds}
    info: List[dict] = []
    for target, plist in preds.items():
        for p in plist:
            ok, reason = p.available()
            record = p.provenance()
            if ok:
                try:
                    values[target][p.name] = p.predict(sequences)
                except Exception as exc:  # noqa: BLE001 - any tool failure must not stop the batch
                    ok, reason = False, f"{type(exc).__name__}: {exc}"
            if not ok:
                notes.append(f"{target} predictor '{p.name}' unavailable: {reason}")
                record.update(available=False, reason=reason)
            info.append(record)
    return values, info


def screen(records: Sequence[Record], cfg: Config, predictors: Optional[Dict[str, List[Predictor]]] = None,
           reference: Optional[detect.ReferenceIndex] = None, input_hash: str = "",
           issues: Optional[List[Issue]] = None, reference_info: Optional[dict] = None,
           seed: Optional[int] = None, cache_dir: Optional[str] = None,
           on_stage: Optional[Callable[[str, int, int], None]] = None) -> ScreenResult:
    """Score and rank ``records`` under ``cfg``. Deterministic for a given input, config and seed."""
    seed = cfg["seed"] if seed is None else seed
    issues = list(issues or [])
    notes: List[str] = []
    records = list(records)
    stage = on_stage or (lambda name, done, total: None)  # progress only; never changes results
    stage("predict", 0, 1)
    if predictors is None:
        predictors = build_predictors(cfg, cache_dir=cache_dir)
    sequences = list(dict.fromkeys(r.sequence for r in records))
    values, pred_info = _run_predictors(predictors, sequences, notes) if records else ({t: {} for t in predictors}, [])

    stage("predict", 1, 1)
    primary = cfg["predictors"]["activity_primary"]
    activity_name = primary if primary in values["activity"] else next(iter(values["activity"]), None)
    if records and activity_name is None:
        notes.append("no activity predictor available; the activity objective is 0 for every peptide")
    elif activity_name != primary:
        notes.append(f"primary activity predictor '{primary}' unavailable; using '{activity_name}' for ranking")
    if records and not (values["haemolysis"] or values["toxicity"]):
        notes.append("no haemolysis or toxicity predictor available; the safety objective is a neutral 0.5")
    if not cfg.fate_rules:
        notes.append("fate is not scored: no cited fate rules are loaded (fate weight is 0 and the other weights are renormalised)")
    if records and not reference:
        notes.append("detectability is NA and excluded from the ranking: no reference proteome was supplied")
    if not cfg["predictors"].get("toxicity"):
        notes.append("toxicity: not assessed (no predictor installed). NA is not a safety result; the safety objective uses the haemolysis proxy only")
    active = active_objectives(cfg, bool(reference))

    rows: List[dict] = []
    objectives: Dict[str, tuple] = {}
    cap = cfg["liability"]["scale_cap_sites_per_residue"]
    liab = cfg["liability"]
    cyc_mults = [m for m in liab.get("cyclic_multiplier_sensitivity", []) if m != liab["cyclic_multiplier"]]
    alt_rules = liability.without_chymotrypsin_w(cfg.protease_rules) if liab.get("chymotrypsin_include_W") \
        else liability.with_chymotrypsin_w(cfg.protease_rules)
    alt_gut: Dict[str, Dict[str, float]] = {}   # scenario name -> id -> alternative gut score
    tick = max(1, len(records) // 100)
    for n_rec, rec in enumerate(records):
        if n_rec % tick == 0:
            stage("profile", n_rec, len(records))
        s = rec.sequence
        desc = {
            "length": len(s), "charge": round(features.net_charge(s), 2),
            "hydrophobic_fraction": round(features.hydrophobic_fraction(s), 3),
        }
        reasons = check_filters(s, desc, cfg["filters"], rec.cyclic, cfg.get("filters_cyclic"))
        lib_score = liability.liability_score(s, cfg.protease_rules)
        adj = lib_score * (liab["cyclic_multiplier"] if rec.cyclic else 1.0)
        gut = _clip01(1.0 - adj / cap)
        if rec.cyclic:
            for m in cyc_mults:
                alt_gut.setdefault(f"cyclic_x{m:g}", {})[rec.id] = _clip01(1.0 - lib_score * m / cap)
        if "chymotrypsin" in cfg.protease_rules:
            name = "chymotrypsin_without_W" if liab.get("chymotrypsin_include_W") else "chymotrypsin_with_W"
            lib_alt = liability.liability_score(s, alt_rules)
            alt_gut.setdefault(name, {})[rec.id] = _clip01(
                1.0 - lib_alt * (liab["cyclic_multiplier"] if rec.cyclic else 1.0) / cap)
        prod = producibility.assess(s, cfg, rec.cyclic)
        fate_res = fate.assess(s, cfg.fate_rules, cfg["fate"])
        det = detect.assess(s, cfg["detectability"], reference)

        row: dict = {
            "id": rec.id, "sequence": s, "length": len(s),
            "mass_da": round(features.molecular_weight(s), 2), "charge": desc["charge"],
            "hydrophobic_fraction": desc["hydrophobic_fraction"],
            "moment": round(features.hydrophobic_moment(s), 3), "gravy": round(features.gravy(s), 3),
            "cyclic": rec.cyclic, "role": rec.role, "organism": rec.organism, "provenance_tag": rec.source,
            "passes_filters": not reasons, "filter_notes": "; ".join(reasons),
            "needs_oxidative_folding": prod["oxidative_folding"],
            "liability_score": round(lib_score, 4),
            "liability_map": liability.liability_map(s, cfg.protease_rules),
            "gut_score": round(gut, 4), "producibility": round(prod["score"], 4),
            "prod_length": round(prod["sub"]["length"], 4), "prod_cysteines": round(prod["sub"]["cysteines"], 4),
            "prod_hydrophobicity": round(prod["sub"]["hydrophobicity"], 4),
            "prod_motifs": round(prod["sub"]["motifs"], 4), "prod_fusion": round(prod["sub"]["fusion"], 4),
            "litres_per_course": None if prod["litres_per_course"] is None else round(prod["litres_per_course"], 2),
            "fate_category": fate_res["category"], "fate_labile_hits": fate_res["labile_hits"],
            "fate_protective_hits": fate_res["protective_hits"],
            "fate_photosensitive_residues": fate_res["photosensitive_residues"],
            "detect_fragments": " ".join(det["fragments"]),
            "detect_unique_fragments": " ".join(det["unique_fragments"]) if det["uniqueness_checked"] else None,
            "detect_uniqueness_checked": det["uniqueness_checked"],
        }
        for target in ("activity", "haemolysis", "toxicity"):
            for p in predictors[target]:
                col = f"pred_{target}_{p.name.replace('-', '_')}"
                v = values[target].get(p.name, {}).get(s)
                row[col] = None if v is None else round(v, 4)

        harm = [values[t][n][s] for t in ("haemolysis", "toxicity") for n in values[t]]
        o_activity = values["activity"][activity_name][s] if activity_name else 0.0
        o_safety = _clip01(1.0 - max(harm)) if harm else 0.5
        obj = {
            "activity": _clip01(o_activity), "safety": o_safety, "producibility": prod["score"],
            "gut_liability": gut, "fate": fate_res["score"], "detectability": det["score"],
        }
        for k in OBJECTIVES:   # None = NA (fate unscored, detectability without a proteome)
            row[f"obj_{k}"] = None if obj[k] is None else round(obj[k], 4)
        objectives[rec.id] = tuple(obj[k] for k in active)
        rows.append(row)

    stage("profile", len(records), len(records))
    stage("rank", 0, 1)
    # ---- ranking -------------------------------------------------------------------
    raw_w = cfg["weights"]
    total_w = sum(raw_w[k] for k in active) or 1.0
    weights = {k: (raw_w[k] / total_w if k in active else 0.0) for k in OBJECTIVES}   # renormalised over scored objectives
    wvec = [weights[k] for k in active]
    eligible = [r["id"] for r in rows if r["passes_filters"] or cfg["filter_mode"] == "flag"]
    elig_obj = {i: objectives[i] for i in eligible}
    ordered = ranking.weighted_rank(elig_obj, wvec) if elig_obj else []
    rank_of = ranking.ordinal_ranks(ordered)
    score_of = dict(ordered)
    pareto = set(ranking.pareto_front(elig_obj)) if elig_obj else set()
    sens_sets = {n: [ws[k] for k in active] for n, ws in cfg["ranking"]["sensitivity_weight_sets"].items()}
    sens_sets = {n: v for n, v in sens_sets.items() if sum(v) > 0}
    sens = ranking.sensitivity_ranks(elig_obj, sens_sets) if elig_obj else {n: {} for n in sens_sets}
    if "gut_liability" in active and elig_obj:   # scenarios that change only the gut score: same weights, new gut values
        gi = active.index("gut_liability")
        for name, gmap in sorted(alt_gut.items()):
            alt_obj = {i: tuple(gmap.get(i, v[gi]) if n == gi else x for n, x in enumerate(v))
                       for i, v in elig_obj.items()}
            sens[name] = ranking.ordinal_ranks(ranking.weighted_rank(alt_obj, wvec))
            sens_sets[name] = wvec

    stage("cluster", 0, 1)
    rk = cfg["ranking"]
    clusters = cluster_by_kmers({r["id"]: r["sequence"] for r in rows}, rk["cluster"]["k"], rk["cluster"]["threshold"]) if rows else []
    cluster_of = {pid: f"C{n:03d}" for n, members in enumerate(clusters, start=1) for pid in members}
    by_id = {r["id"]: r for r in rows}
    shortlist_order = [
        pid for pid, _ in ordered
        if by_id[pid]["passes_filters"] and by_id[pid]["role"] not in rk["shortlist_exclude_roles"]
    ]
    shortlist = ranking.diverse_shortlist(shortlist_order, cluster_of, rk["shortlist_size"], rk["max_per_cluster"]) if shortlist_order else []

    for r in rows:
        pid = r["id"]
        r["rank"] = rank_of.get(pid)
        r["weighted_score"] = None if pid not in score_of else round(score_of[pid], 4)
        r["pareto"] = pid in pareto
        r["shortlist"] = pid in shortlist
        r["cluster"] = cluster_of[pid]
        for name in sens_sets:
            r[f"rank_{name}"] = sens[name].get(pid)

    stage("finish", 0, 1)
    pred_cols = _pred_columns(rows)
    for col in na_columns(cfg):
        for r in rows:
            r[col] = None
        pred_cols.append(col)
    pred_cols.sort(key=_pred_sort_key)
    columns = BASE_COLUMNS + pred_cols + TAIL_COLUMNS + [f"rank_{n}" for n in sorted(sens_sets)]
    index = {r["id"]: n for n, r in enumerate(rows)}
    rows.sort(key=lambda r: (r["rank"] is None, r["rank"] or 0, index[r["id"]]))

    counts = {
        "records_screened": len(rows), "records_rejected": sum(1 for i in issues if i.level == "error"),
        "pass_filters": sum(1 for r in rows if r["passes_filters"]), "shortlist": len(shortlist),
        "pareto_front": len(pareto),
        "fail_filters": sum(1 for r in rows if not r["passes_filters"]),
        "excluded_from_shortlist_by_filters": sum(
            1 for r in rows if not r["passes_filters"] and r["role"] not in rk["shortlist_exclude_roles"]),
        "needs_oxidative_folding": sum(1 for r in rows if r["needs_oxidative_folding"]),
    }
    if counts["fail_filters"]:
        notes.append(
            f"filters are soft flags in the ranking; {counts['excluded_from_shortlist_by_filters']} peptide(s) that fail them "
            "are kept in the table but excluded from the shortlist (shortlist mode)")
    prov = provenance.build(
        config_hash=cfg.hash, config_files=cfg.file_hashes, input_hash=input_hash, seed=seed,
        predictors=pred_info, weights=weights, panel=cfg["panel"], reference=reference_info or {},
        counts=counts, notes=notes, unconfirmed=cfg.unconfirmed(),
    )
    return ScreenResult(
        rows=rows, columns=columns, issues=issues, notes=notes, cfg=cfg, provenance=prov,
        predictor_info=pred_info, shortlist=shortlist, pareto=sorted(pareto), weights_used=weights,
        sensitivity_sets=sorted(sens_sets),
    )


def _pred_sort_key(col: str):
    order = {"pred_activity": 0, "pred_haemolysis": 1, "pred_toxicity": 2}
    return (next((v for k, v in order.items() if col.startswith(k)), 9), col)


def _pred_columns(rows: List[dict]) -> List[str]:
    cols: List[str] = []
    for r in rows:
        for c in r:
            if c.startswith("pred_") and c not in cols:
                cols.append(c)
    return sorted(cols, key=_pred_sort_key)


def na_columns(cfg: Config) -> List[str]:
    """Mandatory harm columns that must always appear, reported as NA when no predictor is configured."""
    return [f"pred_{t}" for t in ("haemolysis", "toxicity") if not cfg["predictors"].get(t)]
