# Benchmark summary: panel klebsiella

> **SYNTHETIC DEMO DATA. Every number below is meaningless as science.** It only shows that the pipeline runs.

## Data and split
- Labelled peptides: 168 (60 active, 108 inactive at MIC <= 16 uM).
- Organisms: Klebsiella pneumoniae (168). Published data skews towards E. coli; say so if it does here.
- Split by k-mer cluster: 117 train, 51 test (21 active in test). Clusters: 97 (largest 4).
- Seed 42, 300 bootstrap resamples of whole clusters (not single peptides), top k = 5. The operating threshold for MCC, precision and recall was chosen on the training split only.

## Results (held-out test set, 95% bootstrap interval)

| predictor | auroc | mcc | precision | recall | precision_at_5 |
|---|---|---|---|---|---|
| charge-baseline | 0.955 [0.872, 0.995] | 0.394 [0.000, 0.650] | 1.000 [0.000, 1.000] | 0.238 [0.000, 0.533] | 1.000 [1.000, 1.000] |
| logreg-descriptors | 0.960 [0.865, 0.996] | 0.299 [0.000, 0.516] | 1.000 [0.000, 1.000] | 0.143 [0.000, 0.389] | 1.000 [1.000, 1.000] |

## Automatic comparison with the charge baseline
- logreg-descriptors: AUROC interval [0.865, 0.996] overlaps the charge baseline's [0.872, 0.995]; this set does not show that it beats charge alone.

## Notes
- test set has 51 peptides (< 200): top-k is the top 10% = 5

## Honest summary (HUMANS MUST WRITE THIS before any number is cited)
Half a page: where each tool helps, where it fails, and what that implies for use. Also:
- Fill the `explanation` column of every `failures_*.csv` with one line per case.
- State dataset limits (E. coli bias, assay differences, label noise, class balance).
- A prediction is a hypothesis, never a result.
