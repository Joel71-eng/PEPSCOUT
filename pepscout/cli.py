"""Command-line interface.

    pepscout screen input.csv --panel klebsiella --out results/
    pepscout example --out results/example
    pepscout prepare-data raw.csv --panel klebsiella --out data/clean
    pepscout benchmark --clean data/clean/peptides_clean.csv --labels data/clean/labels.csv --out benchmarks/results
    pepscout demo-benchmark --out results/demo      # SYNTHETIC data, pipeline test only
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__, api
from .benchmark import BenchmarkError, run_benchmark
from .config import ConfigError, available_panels, load_config
from .dataprep import DataPrepError, clean_raw
from .demo import make_synthetic_raw
from .example import run_example
from .messages import DISCLAIMER, predicted_by
from .predictors import build_predictors

KNOWN_ERRORS = (ConfigError, DataPrepError, BenchmarkError, FileNotFoundError, ValueError)


def _print_top(result, n: int) -> None:
    rows = [r for r in result.rows if r["rank"] is not None][:n]
    if not rows:
        return
    print(f"\nTop {len(rows)} by documented weights (PREDICTED / HEURISTIC values, not results):")
    print(f"{'rank':>4}  {'id':<16} {'len':>3} {'charge':>6} {'score':>6}  filters  sequence")
    for r in rows:
        print(f"{r['rank']:>4}  {r['id'][:16]:<16} {r['length']:>3} {r['charge']:>6} {r['weighted_score']:>6}  "
              f"{'pass' if r['passes_filters'] else 'FAIL':<7}  {r['sequence']}")


def _summarise(result, paths, top: int) -> None:
    c = result.provenance["counts"]
    print(f"Screened {c['records_screened']} peptide(s); rejected {c['records_rejected']}; "
          f"{c['pass_filters']} pass filters; shortlist {c['shortlist']}; Pareto front {c['pareto_front']}.")
    for issue in result.issues:
        print(f"  {issue}", file=sys.stderr)
    for note in result.notes:
        print(f"  note: {note}")
    _print_top(result, top)
    print("\nWrote:")
    for name, p in paths.items():
        print(f"  {name:<10} {p}")
    print(f"\n{DISCLAIMER}\n{predicted_by(result.provenance)}")


def cmd_screen(a) -> int:
    cfg = load_config(a.config or a.panel)
    parsed_path = Path(a.input)
    if not parsed_path.exists():
        raise FileNotFoundError(f"input file not found: {parsed_path}")
    result = api.screen_file(parsed_path, cfg, a.reference or (), a.cache_dir, a.seed)
    if not result.rows:
        for issue in result.issues:
            print(issue, file=sys.stderr)
        print("error: no valid peptides in the input; nothing to screen.", file=sys.stderr)
        return 2
    paths = api.save_outputs(result, a.out)
    _summarise(result, paths, a.top)
    return 0


def cmd_example(a) -> int:
    result = run_example(a.out, a.panel, a.seed, a.variants, a.library, a.template, a.reference or ())
    paths = {"results": Path(a.out) / "results.csv", "report": Path(a.out) / "report.html",
             "provenance": Path(a.out) / "provenance.json", "tradeoff": Path(a.out) / "tradeoff.svg",
             "controls": Path(a.out) / "controls_summary.csv"}
    _summarise(result, {k: v for k, v in paths.items() if v.exists()}, a.top)
    return 0


def _cutoff_sensitivity(raw, cfg, out) -> None:
    """Relabel the same raw table at 8, 16 and 32 uM and save the class balance (cutoff_sensitivity.csv)."""
    from .benchmark import cutoff_sensitivity, write_cutoff_sensitivity
    sens = cutoff_sensitivity(raw, cfg, Path(out) / "cutoff_runs")
    write_cutoff_sensitivity(sens, Path(out) / "cutoff_sensitivity.csv")
    print("MIC cut-off sensitivity (labelled / active / inactive): " +
          "; ".join(f"{r['cutoff_um']:g} uM: {r['labelled']}/{r['active']}/{r['inactive']}" for r in sens))


def cmd_prepare(a) -> int:
    cfg = load_config(a.config or a.panel)
    report = clean_raw(a.raw, cfg, a.out)
    print(f"Cleaned {report['rows_in']} raw rows -> {report['clean_rows']} peptides, {report['labelled_rows']} labelled "
          f"({report['active']} active, {report['inactive']} inactive at MIC <= {report['label_cutoff_um']} uM).")
    print(f"Dropped: {report['rows_dropped'] or 'nothing'}; ambiguous one-sided values not labelled: "
          f"{report['ambiguous_one_sided_not_labelled']}.")
    print(f"Wrote peptides_clean.csv, labels.csv, cleaning_report.json in {a.out}")
    _cutoff_sensitivity(a.raw, cfg, a.out)
    print("Check each source database's licence before committing or sharing this data.")
    return 0


def _benchmark(a, clean: str, labels: str, out: str) -> int:
    cfg = load_config(a.config or a.panel)
    res = run_benchmark(clean, labels, cfg, out, a.seed, a.n_boot, not a.no_train, a.split_file)
    if res["synthetic"]:
        print("*** SYNTHETIC DEMO DATA: these numbers are meaningless as science. ***")
    print(f"Benchmark on {res['n_test']} held-out peptides (train {res['n_train']}). Results in {res['out_dir']}:")
    for name, ms in sorted(res["metrics"].items()):
        v = ms["auroc"]
        print(f"  {name:<20} AUROC {v[0]:.3f} [{v[1]:.3f}, {v[2]:.3f}]")
    for n in res["notes"]:
        print(f"  note: {n}")
    print("Read benchmark_summary.md and write the honest summary before citing any number.")
    return 0


def cmd_benchmark(a) -> int:
    return _benchmark(a, a.clean, a.labels, a.out)


def cmd_demo(a) -> int:
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    raw = out / "synthetic_raw_DEMO.csv"
    n = make_synthetic_raw(raw, seed=a.seed)
    print(f"*** Generated {n} SYNTHETIC rows in {raw}. Not real data. ***")
    cfg = load_config(a.config or a.panel)
    clean_raw(raw, cfg, out / "clean")
    _cutoff_sensitivity(raw, cfg, out / "clean")
    return _benchmark(a, str(out / "clean" / "peptides_clean.csv"), str(out / "clean" / "labels.csv"),
                      str(out / "benchmark"))


def cmd_panels(a) -> int:
    for name in available_panels():
        cfg = load_config(name)
        print(f"{name:<12} {cfg['description']}")
    return 0


def cmd_check(a) -> int:
    cfg = load_config(a.config or a.panel)
    print(f"panel {cfg['panel']} (config hash {cfg.hash[:12]})")
    for target, plist in build_predictors(cfg).items():
        if not plist:
            print(f"  {target:<11} none configured (column reads: not assessed; NA is not a safety result)")
        for p in plist:
            ok, reason = p.available()
            print(f"  {target:<11} {p.name:<18} {'available' if ok else 'UNAVAILABLE: ' + reason}")
    print(f"  fate rules loaded: {len(cfg.fate_rules)}")
    print(f"  unconfirmed proposals: {', '.join(cfg.unconfirmed()) or 'none'}")
    return 0


def cmd_validate_haemolysis(a) -> int:
    from . import validate_haemolysis as vh
    cfg = load_config(a.config or a.panel)
    rows = vh.read_measurements(a.table, a.column)
    if len(rows) < 20:
        print(f"error: need at least 20 readable rows with a '{a.column}' column; found {len(rows)}", file=sys.stderr)
        return 2
    higher = not a.lower_is_more_haemolytic
    hf, mo = cfg["haemolysis_proxy"]["hydrophobic_fraction"], cfg["haemolysis_proxy"]["moment"]
    print(f"{len(rows)} measured peptides; Spearman rho (proxy vs measurement) = "
          f"{vh.proxy_correlation(rows, tuple(hf), tuple(mo), higher):.3f}")
    if a.recalibrate:
        for k, v in vh.recalibrate(rows, cfg, higher).items():
            print(f"  {k}: {v}")
    print("A prediction is a hypothesis, never a result. Freeze ramps in the config only after the science lead agrees.")
    return 0


def cmd_app(a) -> int:
    from .app import launch
    launch(a.host, a.port, a.share)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pepscout", description="Deployment-aware peptide screening. "
                                "A prediction is a hypothesis, never a result.")
    p.add_argument("--version", action="version", version=f"pepscout {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp, panel=True):
        if panel:
            sp.add_argument("--panel", default="klebsiella", help="packaged panel name (see 'pepscout panels')")
            sp.add_argument("--config", help="path to your own config YAML (overrides --panel)")

    s = sub.add_parser("screen", help="screen and rank peptides from a CSV, FASTA or text file")
    s.add_argument("input")
    common(s)
    s.add_argument("--out", default="results")
    s.add_argument("--reference", action="append", help="reference proteome FASTA (repeatable)")
    s.add_argument("--seed", type=int)
    s.add_argument("--cache-dir", help="cache directory for slow external predictors")
    s.add_argument("--top", type=int, default=10, help="rows to print")
    s.set_defaults(func=cmd_screen)

    e = sub.add_parser("example", help="run the worked example (references, controls, variants, a cyclotide)")
    e.add_argument("--panel", default="klebsiella")
    e.add_argument("--out", default="results/example")
    e.add_argument("--seed", type=int)
    e.add_argument("--variants", type=int, default=6)
    e.add_argument("--library", help="library CSV (default: packaged example)")
    e.add_argument("--template", help="id of the peptide to make variants of")
    e.add_argument("--reference", action="append")
    e.add_argument("--top", type=int, default=10)
    e.set_defaults(func=cmd_example)

    d = sub.add_parser("prepare-data", help="clean a raw MIC table into peptides_clean.csv and labels.csv")
    d.add_argument("raw")
    common(d)
    d.add_argument("--out", default="data/clean")
    d.set_defaults(func=cmd_prepare)

    b = sub.add_parser("benchmark", help="cluster-split benchmark with bootstrap intervals")
    b.add_argument("--clean", required=True)
    b.add_argument("--labels", required=True)
    common(b)
    b.add_argument("--out", default="benchmarks/results")
    b.add_argument("--seed", type=int)
    b.add_argument("--n-boot", type=int)
    b.add_argument("--no-train", action="store_true", help="skip the small trained model")
    b.add_argument("--split-file", help="frozen split JSON (created if missing)")
    b.set_defaults(func=cmd_benchmark)

    m = sub.add_parser("demo-benchmark", help="run prepare-data and benchmark on SYNTHETIC data (pipeline test)")
    common(m)
    m.add_argument("--out", default="results/demo")
    m.add_argument("--seed", type=int, default=42)
    m.add_argument("--n-boot", type=int, default=300)
    m.add_argument("--no-train", action="store_true")
    m.add_argument("--split-file", default=None)
    m.set_defaults(func=cmd_demo)

    sub.add_parser("panels", help="list packaged panels").set_defaults(func=cmd_panels)
    c = sub.add_parser("check", help="show which predictors are available and what is unconfirmed")
    common(c)
    c.set_defaults(func=cmd_check)

    v = sub.add_parser("validate-haemolysis", help="rank-correlate the haemolysis proxy with measured haemolysis")
    common(v)
    v.add_argument("table", help="CSV with a 'sequence' column and a measurement column")
    v.add_argument("--column", default="haemolysis", help="measurement column (default: haemolysis)")
    v.add_argument("--lower-is-more-haemolytic", action="store_true", help="use for HC50 values")
    v.add_argument("--recalibrate", action="store_true", help="grid-search ramps on training clusters, test on held-out")
    v.set_defaults(func=cmd_validate_haemolysis)

    w = sub.add_parser("app", help="launch the web interface (needs: pip install 'pepscout[app]')")
    w.add_argument("--host", default="127.0.0.1")
    w.add_argument("--port", type=int, default=7860)
    w.add_argument("--share", action="store_true")
    w.set_defaults(func=cmd_app)
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except KNOWN_ERRORS as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
