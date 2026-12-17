"""Build NUMBERS_SHEET.md: every figure is read from a file in this repository, and its source file is named.

Usage:  python scripts/make_numbers_sheet.py [--bench benchmarks/results/synthetic_demo] [--out NUMBERS_SHEET.md]
Point --bench at a real panel folder (it holds clean/ and benchmark/) to produce the real sheet.
Anything that is not in a file is printed as PENDING; nothing is filled in by hand.
"""
import argparse, csv, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _j(p):
    p = Path(p)
    return json.loads(p.read_text()) if p.exists() else None


def _rows(p):
    p = Path(p)
    return list(csv.DictReader(p.open())) if p.exists() else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", default="benchmarks/results/synthetic_demo")
    ap.add_argument("--example", default="examples/klebsiella")
    ap.add_argument("--out", default="NUMBERS_SHEET.md")
    a = ap.parse_args()
    bench, ex = ROOT / a.bench, ROOT / a.example
    clean = _j(bench / "clean/cleaning_report.json")
    prov = _j(bench / "benchmark/provenance.json")
    metrics = _rows(bench / "benchmark/metrics.csv")
    cut = _rows(bench / "clean/cutoff_sensitivity.csv")
    eprov = _j(ex / "provenance.json")
    res = _rows(ex / "results.csv")
    tf = next((ROOT / f for f in ("docs/test_results_colab.txt", "docs/test_results.txt") if (ROOT / f).exists()), None)
    tr = tf.read_text() if tf else ""
    m = re.search(r"(\d+) passed(?:, (\d+) skipped)?", tr)
    L = []
    synthetic = bool(clean and "SYNTHETIC" in clean.get("source_dbs", []))
    L.append("# PepScout numbers sheet\n")
    if synthetic:
        L.append("> **THESE BENCHMARK NUMBERS COME FROM SYNTHETIC DEMO DATA. They are not results and must not be quoted as such.** "
                 "Run the real panel and regenerate with `--bench` pointing at it.\n")
    L.append("Every figure below is read from the file named beside it by `scripts/make_numbers_sheet.py`.\n")
    L.append("## Data (source: %s/clean/cleaning_report.json)\n" % a.bench)
    if clean:
        L += ["| Item | Value |", "|---|---|",
              f"| Source database(s) | {', '.join(clean['source_dbs'])} |",
              f"| Retrieval date(s) | {', '.join(clean['retrieval_dates'])} |",
              f"| Rows retrieved | {clean['rows_in']} |",
              f"| Rows dropped, by cleaning rule | {clean['rows_dropped'] or 'none'} |",
              f"| Rows kept (clean) | {clean['clean_rows']} |",
              f"| Organism strings (distinct / top 3) | {len(clean['organisms'])} / " + ", ".join(f"{k} ({v})" for k, v in sorted(clean['organisms'].items(), key=lambda kv: -kv[1])[:3]) + " |",
              f"| Distinct peptide sequences kept | {len({r['sequence'] for r in _rows(bench / 'clean/peptides_clean.csv')}) or 'PENDING'} |",
              f"| MIC cut-off for active (uM) | {clean['label_cutoff_um']} |",
              f"| Labelled measurements, panel {clean['panel']} (one row per peptide and strain) | {clean['labelled_rows']} (active {clean['active']}, inactive {clean['inactive']}) |",
              f"| Licence/terms | {', '.join(clean['licences'])} |", ""]
    else:
        L.append("PENDING real data: no cleaning report found.\n")
    L.append("## Split and benchmark (source: %s/benchmark/)\n" % a.bench)
    if prov:
        c = prov["counts"]
        L += ["| Item | Value |", "|---|---|", f"| Train (records) | {c['train']} |", f"| Test (records) | {c['test']} (active {c['test_active']}) |",
              f"| Clusters | {prov['cluster_stats']['n_clusters']} |", f"| Top-k | {c['top_k']} |",
              f"| Bootstrap resamples (by cluster) | {c['bootstrap_resamples']} |",
              f"| Tools | " + "; ".join(f"{p['tool']} v{p['version']} ({p['target']})" for p in prov["predictors"] if p.get("available")) + " |",
              f"| PepScout version | {prov['pepscout_version']} |", f"| Config hash | {prov['config_hash'][:16]} |", ""]
    if metrics:
        L += ["| Tool | Metric | Value | 95% interval |", "|---|---|---|---|"]
        for r in metrics:
            L.append(f"| {r['predictor']} | {r['metric']} | {r['value']} | {r['ci_low']} to {r['ci_high']} |")
        L.append("")
    if cut:
        L += ["### Sensitivity to the MIC cut-off", "", "| " + " | ".join(cut[0].keys()) + " |", "|" + "---|" * len(cut[0])]
        L += ["| " + " | ".join(r.values()) + " |" for r in cut]
        L.append("")
    L.append("## Worked example (source: %s/results.csv, provenance.json)\n" % a.example)
    if res:
        L += ["| Rank | Id | Role | Length | Charge | Activity score | Tool |", "|---|---|---|---|---|---|---|"]
        tool = "charge-baseline v1"
        for r in res[:10]:
            L.append(f"| {r['rank']} | {r['id']} | {r['role']} | {r['length']} | {r['charge']} | {r['pred_activity_charge_baseline']} | {tool} (predicted) |")
        L.append("")
        L.append(f"Peptides screened: {eprov['counts']['records_screened']}; shortlist {eprov['counts']['shortlist']}; "
                 f"PepScout {eprov['pepscout_version']}; input sha256 {eprov['input_sha256'][:16]}.\n")
    L.append(f"## Unit tests (source: {tf.relative_to(ROOT) if tf else 'none'})\n")
    L.append(f"{m.group(1)} passed, {m.group(2) or 0} skipped.\n" if m else "PENDING: no test result file.\n")
    L.append("## Cost scenarios (source: configs/base.yaml via producibility.cost_scenarios; assumptions, not prices)\n")
    from pepscout.config import load_config
    from pepscout.producibility import cost_scenarios
    cfg = load_config("klebsiella")
    sc = cfg["cost_scenarios"]
    L += ["Example peptide 2500 Da, 7 days. Litres of culture per course.\n", "| Titre g/L | Recovery | Dose mg/day | Litres |", "|---|---|---|---|"]
    for r in cost_scenarios(2500.0, cfg["fusion"]["carrier_mw_da"], sc["titre_g_per_l"], sc["recovery"], sc["dose_mg_day"], 7):
        L.append(f"| {r['titre_g_per_l']} | {r['recovery']} | {r['dose_mg_day']} | {r['litres_per_course']:.1f} |")
    L.append("")
    L.append("## Not yet available (PENDING)\n\n- Real DBAASP/APD3 retrieval counts, real panel metrics (Klebsiella pneumoniae all strains; E. coli)\n"
             "- Haemolysis-proxy validation result (needs measured data)\n- Commit hashes (no git repository in the build sandbox)\n")
    (ROOT / a.out).write_text("\n".join(L))
    print("wrote", a.out)


if __name__ == "__main__":
    main()
