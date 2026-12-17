# PepScout numbers sheet

Every figure below is read from the file named beside it by `scripts/make_numbers_sheet.py`.

## Data (source: benchmarks/results/klebsiella/clean/cleaning_report.json)

| Item | Value |
|---|---|
| Source database(s) | DBAASP |
| Retrieval date(s) | 2026-12-16 |
| Rows retrieved | 1772 |
| Rows dropped, by cleaning rule | {'conflicting_one_sided_values': 2, 'mic_range_or_unreadable': 189, 'non_standard_or_empty_sequence': 399} |
| Rows kept (clean) | 1000 |
| Organism strings (distinct / top 3) | 55 / Klebsiella pneumoniae (613), Klebsiella pneumoniae ATCC 700603 (120), Klebsiella pneumoniae ATCC 13883 (87) |
| Distinct peptide sequences kept | 661 |
| MIC cut-off for active (uM) | 16 |
| Labelled measurements, panel klebsiella (one row per peptide and strain) | 966 (active 513, inactive 453) |
| Licence/terms | DBAASP terms and conditions |

## Split and benchmark (source: benchmarks/results/klebsiella/benchmark/)

| Item | Value |
|---|---|
| Train (records) | 673 |
| Test (records) | 293 (active 181) |
| Clusters | 405 |
| Top-k | 20 |
| Bootstrap resamples (by cluster) | 1000 |
| Tools | charge-baseline v1 (activity); logreg-descriptors v1 (activity) |
| PepScout version | 0.1.0 |
| Config hash | 37b3d07ba9a96e35 |

| Tool | Metric | Value | 95% interval |
|---|---|---|---|
| charge-baseline | auroc | 0.756 | 0.628 to 0.829 |
| charge-baseline | mcc | 0.089 | -0.054 to 0.325 |
| charge-baseline | precision | 0.760 | 0.600 to 0.929 |
| charge-baseline | recall | 0.105 | 0.038 to 0.296 |
| charge-baseline | precision_at_20 | 0.760 | 0.550 to 0.889 |
| logreg-descriptors | auroc | 0.773 | 0.653 to 0.843 |
| logreg-descriptors | mcc | 0.034 | -0.096 to 0.243 |
| logreg-descriptors | precision | 0.688 | 0.429 to 0.909 |
| logreg-descriptors | recall | 0.061 | 0.012 to 0.208 |
| logreg-descriptors | precision_at_20 | 0.650 | 0.500 to 0.875 |

### Sensitivity to the MIC cut-off

| cutoff_um | labelled | active | inactive |
|---|---|---|---|
| 8 | 977 | 404 | 573 |
| 16 | 966 | 513 | 453 |
| 32 | 947 | 596 | 351 |

## Worked example (source: examples/klebsiella_real/results.csv, provenance.json)

| Rank | Id | Role | Length | Charge | Activity score | Tool |
|---|---|---|---|---|---|---|
| 1 | scr_pos_00ce99f0_klebsiellapn | negative_control | 24 | 6.1 | 0.7625 | charge-baseline v1 (predicted) |
| 2 | scr_pos_021b6b9c_klebsiellapn | negative_control | 24 | 6.0 | 0.75 | charge-baseline v1 (predicted) |
| 3 | pos_021b6b9c_klebsiellapn | positive_control | 24 | 6.0 | 0.75 | charge-baseline v1 (predicted) |
| 4 | scr_pos_0de577ac_klebsiellapn | negative_control | 17 | 6.0 | 0.75 | charge-baseline v1 (predicted) |
| 5 | pos_00ce99f0_klebsiellapn | positive_control | 24 | 6.1 | 0.7625 | charge-baseline v1 (predicted) |
| 6 | var_pos_00ce99f0_klebsiellapn_02 | variant | 24 | 6.1 | 0.7625 | charge-baseline v1 (predicted) |
| 7 | var_pos_00ce99f0_klebsiellapn_04 | variant | 24 | 6.1 | 0.7625 | charge-baseline v1 (predicted) |
| 8 | var_pos_00ce99f0_klebsiellapn_06 | variant | 24 | 6.1 | 0.7625 | charge-baseline v1 (predicted) |
| 9 | var_pos_00ce99f0_klebsiellapn_01 | variant | 24 | 6.1 | 0.7625 | charge-baseline v1 (predicted) |
| 10 | var_pos_00ce99f0_klebsiellapn_03 | variant | 24 | 6.1 | 0.7625 | charge-baseline v1 (predicted) |

Peptides screened: 17; shortlist 9; PepScout 0.1.0; input sha256 b31cc6b3e9910027.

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
