# PepScout v0.1.0: final report (status as of 17 Dec 2026)

Rule used: "done" means a file in this package proves it. Nothing here is a lab result. Everything the tool outputs is a prediction.
No git repository exists in the build sandbox, so commit hashes are not recorded (`git_commit: unknown` in provenance files). Tag and hash on your PC.

## Update 17 Dec (after the corrected Colab run)
Valid real-data results (DBAASP retrieved 2026-12-16, MIC cut-off 16 uM, cluster split seed 42, cluster bootstrap 1000; every figure is in NUMBERS_SHEET_klebsiella.md / NUMBERS_SHEET_ecoli.md):
| Panel | Records (train / test) | Charge baseline AUROC [95%] | logreg-descriptors AUROC [95%] |
|---|---|---|---|
| Klebsiella pneumoniae (all strains) | 673 / 293 (181 active in test) | 0.756 [0.628, 0.829] | 0.773 [0.653, 0.843] |
| Escherichia coli | 1,713 / 739 (411 active in test) | 0.706 [0.646, 0.766] | 0.714 [0.655, 0.772] |
Reading it honestly: the trained model does not beat the charge baseline (intervals overlap); MCC is near zero (-0.05 to 0.33 Klebsiella) because the operating threshold chosen on training data catches few actives (recall 0.06 to 0.14); precision at 20 is 0.65 to 0.76. The Klebsiella test set is 62% active. Records are peptide x strain measurements, so a peptide appears once per strain; the split is by sequence cluster so no cluster spans train and test.
The first (16 Dec) real benchmark was wrong because of an id collision between strains; it was fixed and these numbers replace it.
| Item | Status |
|---|---|
| T1 | PASSED on Colab: 186 passed, 1 skipped (docs/test_results_colab.txt). The build now has 187 tests; re-run Part 1 once on the final zip. |
| Space | Updated by notebook (commit c6b37332). Footer links hidden; About credits Gradio and the host. |
| D5 | Real worked example rebuilt with distinct controls: 5 held-out actives, 5 scrambles, variants, and the cyclotide Kalata-B1 (UniProt P56254, Peptide 89-117, Oldenlandia affinis). Byte-identical on rerun. **All 5 scrambled copies rank above their real parent** (ranks 1/5, 2/3, 4/12, 13/16, 14/17): the charge-only baseline cannot tell a scramble from its parent, and this must be stated in the entry. |
| Site and install | docs/index.html (+ manifest, service worker, icons, offline page): see docs/HOSTING.md. Must be switched on in GitHub Pages and APP_URL checked. |
| Open (people) | one-line reasons for 20 worst errors per tool and panel (AUTO-DESCRIPTION is pre-filled); AI_USE "Checked by"; VERIFY/PROPOSAL approvals; haemolysis proxy validation (needs measured data); proteomes; fate rules; phone test T5/T6/D9; git-history scan; tag; final Colab run of Parts 1 to 3 on the sealed zip. |
| Not committed | cleaned data tables (DBAASP redistribution terms unchecked); regenerate with the notebook. |

## Deliverables
| # | Status | Note |
|---|---|---|
| D1 Release | done with a note | MIT licence, pinned requirements, README, 184 tests pass from a clean venv (docs/test_results.txt). **You must tag v0.1.0 and attach the zip.** One skipped test = Macrel, not installed in the clean env. |
| D2 Live app | done with a note | Phone layout fixed and checked with 39 automated checks at 360 px and 1280 px (all sections, upload, charts, no sideways scroll). **Not tested on the TECNO Spark 20 or after a Space restart: needs you.** Static fallback: examples/klebsiella/report.html. |
| D3 Benchmark pack | done with a note | Full machinery done (cluster bootstrap intervals, charge baseline vs predictor, cut-offs 8/16/32 uM, ROC and precision-at-k plots, ten worst FP/FN, split IDs, one command). Only a SYNTHETIC demo run exists in benchmarks/results/synthetic_demo. **Real Klebsiella and E. coli panels need real data**: DBAASP and APD3 are blocked from the build sandbox. One-line notes on the worst errors still to be written by a person. |
| D4 Data provenance | not done | Needs real retrieval. data/README.md has the table; `pepscout prepare-data` writes counts, dates and licences automatically. |
| D5 Worked example | done with a note | Built, byte-identical on rerun, hashes recorded. It uses the packaged demo library (magainin 2 demo string, scrambles, variants, one SYNTHETIC cyclic string), not held-out real actives or real cyclotides. **Where controls rank: the scrambled magainin 2 ranks 2 and its parent ranks 5.** The charge-only baseline cannot tell a scramble from its parent (same composition) and the haemolysis proxy scores the scramble lower, so it rises. State this plainly; it is a limit of the baseline, not evidence. Kalata B1 accession still to be supplied. |
| D6 Science values | done with a note | All inputs wired (fate unscored, weights, chymotrypsin F,Y with W flag, cyclic profile, cost table, toxicity "not assessed", panel name). Entries still marked VERIFY or PROPOSAL are listed by `config.unconfirmed()` and need the science lead's written approval. Detectability stays NA until the four proteomes are loaded. Haemolysis-proxy validation needs measured data (`pepscout validate-haemolysis`). |
| D7 Wording | done | Tool name and version on every predicted value; "predicted" throughout; disclaimer on every results page; no "safe", "will work", "proven", "ESBL". |
| D8 Docs | done with a note | AI_USE (the "Checked by" column must be filled by a person), RESPONSIBLE_USE, THIRD_PARTY (Macrel LICENSE read: MIT), LIMITATIONS (ten bullets), architecture.png. |
| D9 Media | not done | Phone screenshots and the ~2 min MP4 must be made on the phone. |
| D10 Security | done with a note | Working tree scan: 109 files, 0 possible secrets (evidence/D10_secret_scan_tree.txt). **Scan git history on your PC** (command printed by scripts/scan_secrets.py). Only sequences accepted, 100 residues max, nothing stored, dependencies pinned. |
| D11 APK | not done | Optional; left out. |

## Acceptance tests
| Test | Status | Evidence |
|---|---|---|
| T1 clean install | done | docs/test_results.txt |
| T2 reproducibility | done | evidence/T2_hashes.txt (5 of 5 files identical on rerun) |
| T3 speed | done with a note | 20 peptides in 0.02 s on the build machine (evidence/T3_timing.txt). Repeat on the 8 GB laptop with scripts/make_evidence.py. |
| T4 bad input | done | evidence/T4_bad_input.txt: 4 valid, 6 issues reported, batch continued |
| T5 phone | not done | Needs the TECNO Spark 20 and recordings. |
| T6 fallback | done with a note | examples/klebsiella/report.html is self-contained; screenshot of it opened offline still to be taken. |
| T7 numbers | done with a note | NUMBERS_SHEET.md is generated from files; benchmark rows are SYNTHETIC until real data is run. |

## What you must do before 19 Dec
1. Press Test connection for DBAASP and APD3 locally (or upload exports), run `pepscout prepare-data` and the benchmark for both panels, then `python scripts/make_numbers_sheet.py --bench <real folder>`.
2. Run `scripts/make_evidence.py` on the 8 GB laptop; repeat the phone test and recording; take the offline-report screenshot.
3. Fill AI_USE "Checked by"; scan git history; commit with CHANGELOG; tag v0.1.0; check the live Space wakes.
4. Send the science lead the VERIFY/PROPOSAL list for written approval before the 18 Dec freeze.
5. Upload the "final deliverables" you mentioned; none had arrived when this was built.
