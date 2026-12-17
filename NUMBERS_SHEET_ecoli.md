# PepScout numbers sheet

Every figure below is read from the file named beside it by `scripts/make_numbers_sheet.py`.

## Data (source: benchmarks/results/ecoli/clean/cleaning_report.json)

| Item | Value |
|---|---|
| Source database(s) | DBAASP |
| Retrieval date(s) | 2026-12-16 |
| Rows retrieved | 3978 |
| Rows dropped, by cleaning rule | {'mic_range_or_unreadable': 432, 'non_standard_or_empty_sequence': 489} |
| Rows kept (clean) | 2467 |
| Organism strings (distinct / top 3) | 170 / Escherichia coli (1308), Escherichia coli ATCC 25922 (417), Escherichia coli UB1005 (58) |
| Distinct peptide sequences kept | 1461 |
| MIC cut-off for active (uM) | 16 |
| Labelled measurements, panel ecoli (one row per peptide and strain) | 2452 (active 1436, inactive 1016) |
| Licence/terms | DBAASP terms and conditions |

## Split and benchmark (source: benchmarks/results/ecoli/benchmark/)

| Item | Value |
|---|---|
| Train (records) | 1713 |
| Test (records) | 739 (active 411) |
| Clusters | 892 |
| Top-k | 20 |
| Bootstrap resamples (by cluster) | 1000 |
| Tools | charge-baseline v1 (activity); logreg-descriptors v1 (activity) |
| PepScout version | 0.1.0 |
| Config hash | 21456a1d3d223eb5 |

| Tool | Metric | Value | 95% interval |
|---|---|---|---|
| charge-baseline | auroc | 0.706 | 0.646 to 0.766 |
| charge-baseline | mcc | 0.085 | -0.004 to 0.189 |
| charge-baseline | precision | 0.670 | 0.545 to 0.833 |
| charge-baseline | recall | 0.144 | 0.084 to 0.219 |
| charge-baseline | precision_at_20 | 0.670 | 0.545 to 0.833 |
| logreg-descriptors | auroc | 0.714 | 0.655 to 0.772 |
| logreg-descriptors | mcc | 0.087 | -0.001 to 0.182 |
| logreg-descriptors | precision | 0.679 | 0.550 to 0.818 |
| logreg-descriptors | recall | 0.134 | 0.081 to 0.195 |
| logreg-descriptors | precision_at_20 | 0.675 | 0.325 to 0.900 |

### Sensitivity to the MIC cut-off

| cutoff_um | labelled | active | inactive |
|---|---|---|---|
| 8 | 2454 | 1123 | 1331 |
| 16 | 2452 | 1436 | 1016 |
| 32 | 2432 | 1660 | 772 |

## Unit tests (source: docs/test_results_colab.txt)

186 passed, 1 skipped.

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
