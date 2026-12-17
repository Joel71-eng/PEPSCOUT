# Validation record

What has actually been checked, when, and with what result. Add a row whenever you check something new. **Anything not listed here has not been validated.**

## 1. Descriptors vs Biopython (2026-12-06, Biopython 1.88)

`python scripts/crosscheck_descriptors.py` on the 6 peptides in `pepscout/data/example_library.csv`.

| Descriptor | Result | Explanation |
|---|---|---|
| GRAVY | identical (max difference 0.0000) | both use Kyte-Doolittle |
| Molecular weight | max difference 0.062 Da | slightly different residue mass tables |
| Net charge | ours is about 0.25-0.30 higher than Biopython's `charge_at_pH(7.0)`; Pearson r = 1.000 | ours counts K, R, 0.1 H, D, E with no termini and no pH curve; Biopython uses Henderson-Hasselbalch with termini |

**Limit:** this is n = 6. The manual asks for about 50 peptides; repeat with a real library and record the tolerances here.

## 2. Macrel wrapper vs a real Macrel 1.6.1 install (2026-12-06)

Installed with `pip install macrel` (1.6.1) and run on 5 test peptides.

- Output layout (`Access, Sequence, AMP_family, [is_AMP,] AMP_probability, Hemolytic, Hemolytic_probability`) matches the parser; the test mock was replaced with a real table.
- **Bug found and fixed:** by default Macrel drops every peptide it classes as non-AMP from its table (3 of 5 here). The wrapper now passes `--keep-negatives`, and matches results on the `Sequence` column because Macrel's `Access` identifiers are arbitrary. Regression tests: `test_default_macrel_table_loses_non_amp_rows_and_is_reported`, `test_live_macrel_returns_every_sequence_including_non_amps`.
- Version `1.6.1` is recorded in every provenance file.
- **Not checked:** Macrel's licence for redistribution; behaviour on large batches; other Macrel versions.

## 3. Worked example with and without Macrel (2026-12-06)

Control peptides are random shuffles (same composition) of five published peptides.

| Setting | What happened |
|---|---|
| Charge baseline + haemolysis proxy only | scrambled controls ranked **above** their parents (e.g. `scr_magainin2` above `magainin2`). Expected: identical composition gives identical charge, and the helical-moment proxy is order-dependent. |
| With Macrel for activity and haemolysis | all five scrambles ranked 13-17 of 17, below their parents (Macrel AMP probability, parent vs scramble: magainin2 0.95/0.44, LL37 0.93/0.45, melittin 0.81/0.58, indolicidin 0.88/0.62, cecropinA 0.92/0.31). |

**Caveat:** these are famous, well-studied peptides that are likely in Macrel's own training data, so this is **not independent evidence** that Macrel generalises. It only shows the control mechanism works. Macrel also gave every peptide a high haemolysis probability (0.67-0.93) and rated kalata B1 as likely AMP while seeing it as a linear sequence only (it is cyclic).

## 4. Metrics vs scikit-learn

AUROC (including tied scores), MCC, precision and recall agree with scikit-learn to floating-point tolerance (`tests/test_ranking_split_eval.py`). Needs `scikit-learn` installed; skipped otherwise.

## 5. Reproducibility

`tests/test_pipeline_cli.py::test_reruns_are_byte_identical`: two runs of the worked example with the same seed give byte-identical `results.csv`, `report.html`, `tradeoff.svg` and `controls_summary.csv`; `provenance.json` differs only in `timestamp_utc`.

## 6. Not yet done

- Gut-liability map vs PeptideCutter (manual 10.3 asks for a hand cross-check of a sample).
- Real benchmark on licensed, cleaned Klebsiella data (no real data ships; `demo-benchmark` uses synthetic rows and its numbers mean nothing).
- Reference peptide sequences checked against UniProt/APD3.
- Phone-browser test of the web app and report.

## Added in 0.2.0

- modlAMP 4.3.3: net charge and molecular weight agree with PepScout within 1.0 charge unit and 1.0 Da (`pepscout/crosscheck.py`). Cross-check only.
- Suggester: model reliability is the cluster-held-out AUROC versus a charge-only baseline; reported as unreliable if not better.
- PENDING: live DBAASP and APD3 downloads were tested only against fake fetchers (sandbox could not reach the sites). Run "Test connection" locally and record the result here.

## Added with the science inputs (2026-12-11)

- Magainin 2 demo string: calculated mass 2466.93 Da matches the published value of about 2466.9; helical moment 1.456 (near the top of the 0.3 to 1.5 ramp, so the proxy may over-penalise helical peptides). The earlier worked-example table that named LL-37, melittin and others is superseded: those sequences were typed from memory and were removed from the built-in library.
- PENDING (needs DBAASP haemolysis entries): `pepscout validate-haemolysis table.csv --recalibrate` gives the proxy's Spearman correlation with measured haemolysis and a train/held-out recalibration. Record the result here, then freeze the ramps.
- PENDING: confirm the clustering threshold on 10 known peptide families from real data (`tests/test_science_inputs.py` checks the behaviour on synthetic families).
- Cluster-level bootstrap and a training-split operating threshold are implemented in `pepscout/benchmark.py` and `pepscout/evaluate.py`.
