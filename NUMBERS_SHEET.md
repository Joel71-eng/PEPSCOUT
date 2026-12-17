# PepScout numbers sheet

> **THESE BENCHMARK NUMBERS COME FROM SYNTHETIC DEMO DATA. They are not results and must not be quoted as such.** Run the real panel and regenerate with `--bench` pointing at it.

Every figure below is read from the file named beside it by `scripts/make_numbers_sheet.py`.

## Data (source: benchmarks/results/synthetic_demo/clean/cleaning_report.json)

| Item | Value |
|---|---|
| Source database(s) | SYNTHETIC |
| Retrieval date(s) | synthetic |
| Rows retrieved | 520 |
| Rows dropped, by cleaning rule | none |
| Rows kept (clean) | 337 |
| Organisms | {'Escherichia coli': 169, 'Klebsiella pneumoniae': 168} |
| MIC cut-off for active (uM) | 16 |
| Labelled (benchmarks/results/synthetic_demo panel: klebsiella) | 168 (active 60, inactive 108) |
| Licence/terms | none (synthetic) |

## Split and benchmark (source: benchmarks/results/synthetic_demo/benchmark/)

| Item | Value |
|---|---|
| Train | 117 |
| Test | 51 (active 21) |
| Clusters | 97 |
| Top-k | 5 |
| Bootstrap resamples (by cluster) | 300 |
| Tools | charge-baseline v1 (activity); logreg-descriptors v1 (activity) |
| PepScout version | 0.1.0 |
| Config hash | 37b3d07ba9a96e35 |

| Tool | Metric | Value | 95% interval |
|---|---|---|---|
| charge-baseline | auroc | 0.955 | 0.872 to 0.995 |
| charge-baseline | mcc | 0.394 | 0.000 to 0.650 |
| charge-baseline | precision | 1.000 | 0.000 to 1.000 |
| charge-baseline | recall | 0.238 | 0.000 to 0.533 |
| charge-baseline | precision_at_5 | 1.000 | 1.000 to 1.000 |
| logreg-descriptors | auroc | 0.960 | 0.865 to 0.996 |
| logreg-descriptors | mcc | 0.299 | 0.000 to 0.516 |
| logreg-descriptors | precision | 1.000 | 0.000 to 1.000 |
| logreg-descriptors | recall | 0.143 | 0.000 to 0.389 |
| logreg-descriptors | precision_at_5 | 1.000 | 1.000 to 1.000 |

### Sensitivity to the MIC cut-off

| cutoff_um | labelled | active | inactive |
|---|---|---|---|
| 8 | 168 | 36 | 132 |
| 16 | 168 | 60 | 108 |
| 32 | 168 | 83 | 85 |

## Worked example (source: examples/klebsiella/results.csv, provenance.json)

| Rank | Id | Role | Length | Charge | Activity score | Tool |
|---|---|---|---|---|---|---|
| 1 | demo_cyclic | test_case | 29 | 2.0 | 0.25 | charge-baseline v1 (predicted) |
| 2 | scr_magainin2 | negative_control | 23 | 3.1 | 0.3875 | charge-baseline v1 (predicted) |
| 3 | var_magainin2_05 | variant | 23 | 3.1 | 0.3875 | charge-baseline v1 (predicted) |
| 4 | var_magainin2_02 | variant | 23 | 3.1 | 0.3875 | charge-baseline v1 (predicted) |
| 5 | magainin2 | reference | 23 | 3.1 | 0.3875 | charge-baseline v1 (predicted) |
| 6 | var_magainin2_01 | variant | 23 | 3.1 | 0.3875 | charge-baseline v1 (predicted) |
| 7 | var_magainin2_06 | variant | 23 | 3.1 | 0.3875 | charge-baseline v1 (predicted) |
| 8 | var_magainin2_04 | variant | 23 | 3.1 | 0.3875 | charge-baseline v1 (predicted) |
| 9 | var_magainin2_03 | variant | 23 | 3.1 | 0.3875 | charge-baseline v1 (predicted) |

Peptides screened: 9; shortlist 4; PepScout 0.1.0; input sha256 35351fcc4ad9d3a2.

## Unit tests (source: docs/test_results.txt)

184 passed, 1 skipped.

## Cost scenarios (source: configs/base.yaml via producibility.cost_scenarios; assumptions, not prices)

Example peptide 2500 Da, 7 days. Litres of culture per course.

| Titre g/L | Recovery | Dose mg/day | Litres |
|---|---|---|---|
| 0.06 | 0.3 | 50 | 108.9 |
| 0.06 | 0.3 | 100 | 217.8 |
| 0.06 | 0.3 | 500 | 1088.9 |
| 0.06 | 0.5 | 50 | 65.3 |
| 0.06 | 0.5 | 100 | 130.7 |
| 0.06 | 0.5 | 500 | 653.3 |
| 0.06 | 0.7 | 50 | 46.7 |
| 0.06 | 0.7 | 100 | 93.3 |
| 0.06 | 0.7 | 500 | 466.7 |
| 0.5 | 0.3 | 50 | 13.1 |
| 0.5 | 0.3 | 100 | 26.1 |
| 0.5 | 0.3 | 500 | 130.7 |
| 0.5 | 0.5 | 50 | 7.8 |
| 0.5 | 0.5 | 100 | 15.7 |
| 0.5 | 0.5 | 500 | 78.4 |
| 0.5 | 0.7 | 50 | 5.6 |
| 0.5 | 0.7 | 100 | 11.2 |
| 0.5 | 0.7 | 500 | 56.0 |
| 1.0 | 0.3 | 50 | 6.5 |
| 1.0 | 0.3 | 100 | 13.1 |
| 1.0 | 0.3 | 500 | 65.3 |
| 1.0 | 0.5 | 50 | 3.9 |
| 1.0 | 0.5 | 100 | 7.8 |
| 1.0 | 0.5 | 500 | 39.2 |
| 1.0 | 0.7 | 50 | 2.8 |
| 1.0 | 0.7 | 100 | 5.6 |
| 1.0 | 0.7 | 500 | 28.0 |

## Not yet available (PENDING)

- Real DBAASP/APD3 retrieval counts, real panel metrics (Klebsiella pneumoniae all strains; E. coli)
- Haemolysis-proxy validation result (needs measured data)
- Commit hashes (no git repository in the build sandbox)
