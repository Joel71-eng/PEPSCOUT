# Benchmark summary: panel klebsiella

## Data and split
- Labelled peptides: 966 (513 active, 453 inactive at MIC <= 16 uM).
- Organisms: Klebsiella pneumoniae (590), Klebsiella pneumoniae 001 (1), Klebsiella pneumoniae 002 (1), Klebsiella pneumoniae 003 (1), Klebsiella pneumoniae 1 (3), Klebsiella pneumoniae 1400 (2), Klebsiella pneumoniae 2 (2), Klebsiella pneumoniae 3 (1), Klebsiella pneumoniae 5 (2), Klebsiella pneumoniae 57 USA (1), Klebsiella pneumoniae ATCC 10031 (5), Klebsiella pneumoniae ATCC 12657 (1), Klebsiella pneumoniae ATCC 13822 (3), Klebsiella pneumoniae ATCC 13833 (2), Klebsiella pneumoniae ATCC 13883 (84), Klebsiella pneumoniae ATCC 13885 (1), Klebsiella pneumoniae ATCC 15380 (1), Klebsiella pneumoniae ATCC 2357 (1), Klebsiella pneumoniae ATCC 27736 (4), Klebsiella pneumoniae ATCC 27799 (1), Klebsiella pneumoniae ATCC 33495 (2), Klebsiella pneumoniae ATCC 43816 (2), Klebsiella pneumoniae ATCC 700603 (118), Klebsiella pneumoniae ATCC BAA-1705 (24), Klebsiella pneumoniae ATCC BAA-2146 (32), Klebsiella pneumoniae CCRC 10694 (1), Klebsiella pneumoniae CI 287 (1), Klebsiella pneumoniae CMCC 46117 (2), Klebsiella pneumoniae CR (3), Klebsiella pneumoniae DSM 30104 (6), Klebsiella pneumoniae DSM 681 (4), Klebsiella pneumoniae E406-17 (1), Klebsiella pneumoniae IMP 170 (1), Klebsiella pneumoniae JMI 1052654 (1), Klebsiella pneumoniae K6 ATCC 700603 (1), Klebsiella pneumoniae KCTC 2208 (13), Klebsiella pneumoniae KpC+001825971 (3), Klebsiella pneumoniae LMG 20218 (1), Klebsiella pneumoniae MKP 103 (1), Klebsiella pneumoniae MTCC 7407 (3), Klebsiella pneumoniae NCTC 13442 (2), Klebsiella pneumoniae NCTC 13443 (1), Klebsiella pneumoniae NCTC 418 (1), Klebsiella pneumoniae NCTC 5056 (11), Klebsiella pneumoniae NDM-1 (1), Klebsiella pneumoniae RKI 19/16 (2), Klebsiella pneumoniae RKI 93/10 (2), Klebsiella pneumoniae XJ155017 (1), Klebsiella pneumoniae XJ155018 (1), Klebsiella pneumoniae XJ155019 (1), Klebsiella pneumoniae XJ75297 (1), Klebsiella pneumoniae subsp. ozaenae (1), Klebsiella pneumoniae subsp. pneumoniae CGMCC 1.176 (14). Published data skews towards E. coli; say so if it does here.
- Split by k-mer cluster: 673 train, 293 test (181 active in test). Clusters: 405 (largest 89).
- Seed 42, 1000 bootstrap resamples of whole clusters (not single peptides), top k = 20. The operating threshold for MCC, precision and recall was chosen on the training split only.

## Results (held-out test set, 95% bootstrap interval)

| predictor | auroc | mcc | precision | recall | precision_at_20 |
|---|---|---|---|---|---|
| charge-baseline | 0.756 [0.628, 0.829] | 0.089 [-0.054, 0.325] | 0.760 [0.600, 0.929] | 0.105 [0.038, 0.296] | 0.760 [0.550, 0.889] |
| logreg-descriptors | 0.773 [0.653, 0.843] | 0.034 [-0.096, 0.243] | 0.688 [0.429, 0.909] | 0.061 [0.012, 0.208] | 0.650 [0.500, 0.875] |

## Automatic comparison with the charge baseline
- logreg-descriptors: AUROC interval [0.653, 0.843] overlaps the charge baseline's [0.628, 0.829]; this set does not show that it beats charge alone.

## Honest summary (HUMANS MUST WRITE THIS before any number is cited)
Half a page: where each tool helps, where it fails, and what that implies for use. Also:
- Fill the `explanation` column of every `failures_*.csv` with one line per case.
- State dataset limits (E. coli bias, assay differences, label noise, class balance).
- A prediction is a hypothesis, never a result.
