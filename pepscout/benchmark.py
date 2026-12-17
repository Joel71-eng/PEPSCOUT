"""Benchmark protocol (manual Part 11.1), regenerable with one command.

1. Load the cleaned peptides and their labels for one panel.
2. Cluster by k-mer similarity and split WHOLE clusters into train and test.
3. Freeze the split in ``split.json`` (never silently re-split).
4. Score the held-out set with the charge baseline, a small trained model and
   any available external predictor.
5. Report AUROC, MCC, precision, recall and precision at top k, each with a
   bootstrap interval; breakdowns; the worst false positives and negatives.
6. Save ROC and precision-at-k plots, metrics, provenance and a summary.

The summary ends with a section that HUMANS must write. Numbers alone are not
an honest evaluation.
"""
from __future__ import annotations

import csv
import json
import math
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional

from . import evaluate, plots, provenance
from .config import Config, sha256_file
from .demo import SYNTHETIC_SOURCE
from .predictors import ChargeBaseline, ExternalToolError, LogisticDescriptorModel, Predictor, build_predictors
from .split import cluster_by_kmers, cluster_stats, group_split

LENGTH_BINS = (("<=15", 0, 15), ("16-25", 16, 25), ("26-40", 26, 40), (">40", 41, 10_000))


class BenchmarkError(ValueError):
    """Raised when the dataset cannot support a meaningful benchmark."""


def load_dataset(clean_csv, labels_csv) -> List[dict]:
    """Join peptides_clean.csv and labels.csv on id. Rows without a label are skipped."""
    with open(clean_csv, encoding="utf-8", newline="") as fh:
        clean = {r["id"]: r for r in csv.DictReader(fh)}
    rows = []
    with open(labels_csv, encoding="utf-8", newline="") as fh:
        for lab in csv.DictReader(fh):
            if lab["id"] in clean:
                r = dict(clean[lab["id"]])
                r["active"] = int(lab["active"])
                r["mic_um"] = float(r["mic_um"])
                rows.append(r)
    return rows


def _fmt(x: float) -> str:
    return "NA" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.3f}"


def _make_split(rows: List[dict], cfg: Config, seed: int) -> dict:
    seqs = {r["id"]: r["sequence"] for r in rows}
    clusters = cluster_by_kmers(seqs, cfg["ranking"]["cluster"]["k"], cfg["ranking"]["cluster"]["threshold"])
    label = {r["id"]: r["active"] for r in rows}
    frac = cfg["benchmark"]["test_fraction"]
    for attempt in range(100):  # deterministic retries until both sets contain both classes
        train, test = group_split(clusters, frac, seed + attempt)
        if len({label[i] for i in train}) == 2 and len({label[i] for i in test}) == 2:
            return {"seed": seed, "attempt": attempt, "train": sorted(train), "test": sorted(test),
                    "cluster_stats": cluster_stats(clusters)}
    raise BenchmarkError("could not build a split with both classes in train and test; need more data")


def _load_or_make_split(rows: List[dict], cfg: Config, seed: int, split_file: Path) -> dict:
    ids = {r["id"] for r in rows}
    if split_file.exists():
        split = json.loads(split_file.read_text(encoding="utf-8"))
        if set(split["train"]) | set(split["test"]) != ids:
            raise BenchmarkError(
                f"{split_file} does not match the current data. Delete it to create a new frozen split."
            )
        return split
    split = _make_split(rows, cfg, seed)
    split_file.write_text(json.dumps(split, indent=2) + "\n", encoding="utf-8")
    return split


def _score_all(predictors: Dict[str, Predictor], test_seqs: List[str], notes: List[str]) -> Dict[str, Dict[str, float]]:
    out = {}
    for name, p in predictors.items():
        ok, reason = p.available()
        if ok:
            try:
                out[name] = p.predict(test_seqs)
                continue
            except (ExternalToolError, RuntimeError) as exc:
                reason = str(exc)
        notes.append(f"predictor '{name}' skipped: {reason}")
    return out


def run_benchmark(clean_csv, labels_csv, cfg: Config, out_dir, seed: Optional[int] = None,
                  n_boot: Optional[int] = None, train_model: bool = True,
                  split_file: Optional[str] = None) -> dict:
    seed = cfg["seed"] if seed is None else seed
    n_boot = cfg["benchmark"]["n_bootstrap"] if n_boot is None else n_boot
    threshold, top_k = cfg["benchmark"]["threshold"], cfg["benchmark"]["top_k"]
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows = load_dataset(clean_csv, labels_csv)
    if len(rows) < 20 or len({r["active"] for r in rows}) < 2:
        raise BenchmarkError(f"need at least 20 labelled peptides with both classes; found {len(rows)}")
    by_id = {r["id"]: r for r in rows}
    split = _load_or_make_split(rows, cfg, seed, Path(split_file) if split_file else out / "split.json")
    train = [by_id[i] for i in split["train"]]
    test = [by_id[i] for i in split["test"]]
    notes: List[str] = []

    # ---- predictors -----------------------------------------------------------------
    predictors: Dict[str, Predictor] = {"charge-baseline": ChargeBaseline()}
    for p in build_predictors(cfg)["activity"]:
        predictors.setdefault(p.name, p)
    if train_model:
        try:
            predictors["logreg-descriptors"] = LogisticDescriptorModel().fit(
                [r["sequence"] for r in train], [r["active"] for r in train])
        except ValueError as exc:
            notes.append(f"trained model skipped: {exc}")
    test_seqs = [r["sequence"] for r in test]
    scores = _score_all(predictors, test_seqs, notes)
    y = [r["active"] for r in test]
    bcfg = cfg["benchmark"]
    k = top_k_for(len(test), top_k, bcfg.get("small_test_n", 200), bcfg.get("top_fraction_small_test", 0.10))
    if k != min(top_k, len(test)):
        notes.append(f"test set has {len(test)} peptides (< {bcfg.get('small_test_n', 200)}): top-k is the top 10% = {k}")
    # Operating threshold per predictor from the TRAINING split only (never from the test set).
    train_scores = _score_all({n: p for n, p in predictors.items() if n in scores}, [r["sequence"] for r in train], notes)
    op_thr = {n: operating_threshold(list(sc.values()), bcfg.get("operating_threshold_quantile", 0.90))
              for n, sc in train_scores.items()}
    cluster_of = {pid: n for n, members in enumerate(split_clusters(split, rows, cfg)) for pid in members}
    groups = [cluster_of[r["id"]] for r in test]

    # ---- metrics ---------------------------------------------------------------------
    metrics: Dict[str, dict] = {}
    for name, sc in scores.items():
        s = [sc[r["sequence"]] for r in test]
        metrics[name] = evaluate.evaluate(y, s, op_thr.get(name, threshold), k, n_boot, seed, groups)
    metric_rows = [
        {"predictor": name, "metric": m, "value": _fmt(v[0]), "ci_low": _fmt(v[1]), "ci_high": _fmt(v[2]),
         "n_test": len(test), "n_active_test": sum(y)}
        for name, ms in sorted(metrics.items()) for m, v in ms.items()
    ]
    _write_csv(out / "metrics.csv", metric_rows)

    # ---- breakdowns -------------------------------------------------------------------
    breakdown = []
    for name, sc in sorted(scores.items()):
        groups = {f"length {lab}": [r for r in test if lo <= len(r["sequence"]) <= hi] for lab, lo, hi in LENGTH_BINS}
        groups.update({f"organism {o}": [r for r in test if r["organism"] == o] for o in sorted({r["organism"] for r in test})})
        for gname, g in groups.items():
            yy = [r["active"] for r in g]
            ok = len(g) >= 10 and 0 < sum(yy) < len(yy)
            auc = evaluate.auroc(yy, [sc[r["sequence"]] for r in g]) if ok else float("nan")
            breakdown.append({"predictor": name, "group": gname, "n": len(g), "n_active": sum(yy), "auroc": _fmt(auc)})
    _write_csv(out / "breakdown.csv", breakdown)

    # ---- failures (humans must explain each in one line) --------------------------------
    for name, sc in sorted(scores.items()):
        ranked = sorted(test, key=lambda r: (-sc[r["sequence"]], r["id"]))
        fps = [r for r in ranked if r["active"] == 0][:10]
        fns = [r for r in reversed(ranked) if r["active"] == 1][:10]
        fail = [{"kind": kind, "id": r["id"], "sequence": r["sequence"], "organism": r["organism"],
                 "mic_um": r["mic_um"], "score": _fmt(sc[r["sequence"]]), "explanation": ""}
                for kind, group in (("false_positive", fps), ("false_negative", fns)) for r in group]
        _write_csv(out / f"failures_{name}.csv", fail)

    # ---- plots -------------------------------------------------------------------------
    roc, pk = {}, {}
    for name, sc in scores.items():
        s = [sc[r["sequence"]] for r in test]
        roc[name] = evaluate.roc_points(y, s)
        pk[name] = [(float(kk), evaluate.precision_at_k(y, s, kk)) for kk in range(1, len(test) + 1)]
    (out / "roc.svg").write_text(plots.roc_svg(roc), encoding="utf-8", newline="\n")
    (out / "precision_at_k.svg").write_text(
        plots.lines_svg(pk, "Precision at top k (held-out set)", "k (peptides taken from the top)",
                        "share of true actives", xmax=float(len(test))), encoding="utf-8", newline="\n")

    # ---- provenance ----------------------------------------------------------------------
    synthetic = any(SYNTHETIC_SOURCE in r["source_db"] for r in rows)
    input_hash = provenance.sha256_text(sha256_file(clean_csv) + sha256_file(labels_csv))
    prov = provenance.build(
        config_hash=cfg.hash, config_files=cfg.file_hashes, input_hash=input_hash, seed=seed,
        predictors=[p.provenance() for p in predictors.values()], weights=cfg.normalised_weights(),
        panel=cfg["panel"], reference={}, notes=notes, unconfirmed=cfg.unconfirmed(),
        counts={"labelled": len(rows), "train": len(train), "test": len(test), "test_active": sum(y),
                "bootstrap_resamples": n_boot, "top_k": k},
    )
    prov.update(cluster_stats=split["cluster_stats"], synthetic_data=synthetic, threshold=threshold)
    (out / "provenance.json").write_text(json.dumps(prov, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    summary = render_summary(cfg, rows, train, test, split, metrics, notes, synthetic, k, n_boot, seed)
    (out / "benchmark_summary.md").write_text(summary, encoding="utf-8", newline="\n")
    return {"metrics": metrics, "n_train": len(train), "n_test": len(test), "notes": notes,
            "synthetic": synthetic, "out_dir": str(out)}


def top_k_for(n_test: int, top_k: int, small_n: int = 200, fraction: float = 0.10) -> int:
    """Top-k for precision at k: 20, or the top 10% when the test set has fewer than ``small_n`` peptides."""
    if n_test < small_n:
        return max(1, min(n_test, int(round(n_test * fraction))))
    return min(top_k, n_test)


def operating_threshold(train_scores: List[float], quantile: float = 0.90) -> float:
    """Score threshold chosen on the training split only: the score at the given quantile."""
    if not train_scores:
        return 0.5
    s = sorted(train_scores)
    return s[min(len(s) - 1, int(quantile * len(s)))]


def split_clusters(split: dict, rows: List[dict], cfg: Config) -> List[List[str]]:
    """The k-mer clusters of the labelled rows (same parameters as the split), for cluster-level resampling."""
    seqs = {r["id"]: r["sequence"] for r in rows}
    return cluster_by_kmers(seqs, cfg["ranking"]["cluster"]["k"], cfg["ranking"]["cluster"]["threshold"])


def cutoff_sensitivity(raw_csv, cfg: Config, out_dir, cutoffs=None) -> List[dict]:
    """Re-label the same raw MIC table at several cut-offs (default 8, 16, 32 uM) and count actives.

    The cut-off is a judgement call [J], so its effect on class balance is reported, never hidden.
    """
    from .config import deep_merge, load_config
    from .dataprep import clean_raw
    rows = []
    for c in cutoffs or cfg["benchmark"].get("label_cutoff_sensitivity_um", [8, 16, 32]):
        sub = Config(deep_merge(cfg.data, {"label_cutoff_um": c}), cfg.source, cfg.protease_rules,
                     cfg.fate_rules, cfg.file_hashes)
        rep = clean_raw(raw_csv, sub, Path(out_dir) / f"cutoff_{c:g}")
        rows.append({"cutoff_um": c, "labelled": rep["labelled_rows"], "active": rep["active"], "inactive": rep["inactive"]})
    return rows


def write_cutoff_sensitivity(rows: List[dict], path) -> None:
    """cutoff_sensitivity.csv: the class balance at each MIC cut-off (8, 16 and 32 uM by default)."""
    _write_csv(Path(path), rows)


def _write_csv(path: Path, rows: List[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        if not rows:
            return
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def _compare(metrics: Dict[str, dict]) -> List[str]:
    """Plain statements about whether each predictor clearly beats the baseline (by interval)."""
    lines = []
    base = metrics.get("charge-baseline", {}).get("auroc")
    for name, ms in sorted(metrics.items()):
        if name == "charge-baseline" or base is None:
            continue
        v, lo, hi = ms["auroc"]
        if any(math.isnan(x) for x in (lo, hi, base[1], base[2])):
            lines.append(f"- {name}: AUROC {_fmt(v)}; intervals unavailable, so no comparison with the baseline is possible.")
        elif lo > base[2]:
            lines.append(f"- {name}: AUROC interval [{_fmt(lo)}, {_fmt(hi)}] lies above the charge baseline's [{_fmt(base[1])}, {_fmt(base[2])}] on this held-out set.")
        else:
            lines.append(f"- {name}: AUROC interval [{_fmt(lo)}, {_fmt(hi)}] overlaps the charge baseline's [{_fmt(base[1])}, {_fmt(base[2])}]; this set does not show that it beats charge alone.")
    return lines


def render_summary(cfg: Config, rows, train, test, split, metrics, notes, synthetic, k, n_boot, seed) -> str:
    act = sum(r["active"] for r in rows)
    orgs = Counter(r["organism"] for r in rows)
    out = [f"# Benchmark summary: panel {cfg['panel']}", ""]
    if synthetic:
        out += ["> **SYNTHETIC DEMO DATA. Every number below is meaningless as science.** "
                "It only shows that the pipeline runs.", ""]
    out += [
        "## Data and split",
        f"- Labelled peptides: {len(rows)} ({act} active, {len(rows) - act} inactive at MIC <= {cfg['label_cutoff_um']} uM).",
        f"- Organisms: {', '.join(f'{o} ({n})' for o, n in sorted(orgs.items()))}. Published data skews towards E. coli; say so if it does here.",
        f"- Split by k-mer cluster: {len(train)} train, {len(test)} test ({sum(r['active'] for r in test)} active in test). "
        f"Clusters: {split['cluster_stats']['n_clusters']} (largest {split['cluster_stats']['largest']}).",
        f"- Seed {seed}, {n_boot} bootstrap resamples of whole clusters (not single peptides), top k = {k}. "
        "The operating threshold for MCC, precision and recall was chosen on the training split only.",
        "", "## Results (held-out test set, 95% bootstrap interval)", "",
        "| predictor | " + " | ".join(next(iter(metrics.values())).keys()) + " |",
        "|---|" + "---|" * len(next(iter(metrics.values()))),
    ]
    for name, ms in sorted(metrics.items()):
        out.append(f"| {name} | " + " | ".join(f"{_fmt(v[0])} [{_fmt(v[1])}, {_fmt(v[2])}]" for v in ms.values()) + " |")
    out += ["", "## Automatic comparison with the charge baseline", *(_compare(metrics) or ["- no other predictor to compare."])]
    if notes:
        out += ["", "## Notes", *[f"- {n}" for n in notes]]
    out += [
        "", "## Honest summary (HUMANS MUST WRITE THIS before any number is cited)",
        "Half a page: where each tool helps, where it fails, and what that implies for use. Also:",
        "- Fill the `explanation` column of every `failures_*.csv` with one line per case.",
        "- State dataset limits (E. coli bias, assay differences, label noise, class balance).",
        "- A prediction is a hypothesis, never a result.",
        "",
    ]
    return "\n".join(out)
