# What to learn as programming lead (in priority order)

Dates come from the manual's plan: Gate 3 (MVP + worked example reproduced by one command) is **12 December**; code freeze and tag `v0.1.0` is **18 December**; submit by **22 December** (buffer to 24 December).

1. **Peptide basics (1-2 hours).** Amino acids, net charge, MIC and the ug/mL -> uM conversion, protease cut rules, and why microbes cannot make D-amino acids. Do manual Exercises 1 and 2 with `python -m pepscout` or `from pepscout.features import describe`.
2. **Evaluation without leakage.** Cluster split, AUROC, MCC, precision at top k, bootstrap intervals, and a baseline you must beat. StatQuest: confusion matrix, sensitivity and specificity, ROC and AUC, cross validation. Read `pepscout/split.py` and `evaluate.py`, then run `pepscout demo-benchmark`.
3. **Python engineering.** Packaging (`pyproject.toml`), pytest, argparse CLI, YAML config, `hashlib` for provenance, fixed seeds for byte-identical reruns. Read `tests/test_pipeline_cli.py::test_reruns_are_byte_identical`.
4. **Data cleaning.** Read `dataprep.py`: unit conversion, geometric-mean duplicates, why ranges are dropped.
5. **Cross-check descriptors.** Run `scripts/crosscheck_descriptors.py` on about 50 peptides and write the tolerances in `docs/VALIDATION.md` (charge differs by design: no termini, no pH curve).
6. **Gradio.** `pepscout/app.py` is a paste-and-click UI; test it in a phone browser before 13 December.
7. **Responsible use.** Read `docs/RESPONSIBLE_USE.md` and keep `docs/AI_USE.md` current.

## Questions for the science lead (manual 16.2)

1. Which MIC cut-off defines "active" for the Klebsiella panel, and why? (`label_cutoff_um`)
2. Which databases supply training data, and what are their licences? (`data/README.md`)
3. Who supplies the fate rules, and from which sources? (`configs/fate_rules.yaml`, currently empty)
4. Which proteomes should the uniqueness check use? (`--reference`)
5. Which one or two external predictors may we wrap, and who checks their licences?
6. Chymotrypsin: keep F/Y (sourced) or add W as the manual's starter code does? (`configs/protease_rules.yaml`)
7. Confirm every `PROPOSAL` in `base.yaml` (reports list the unconfirmed ones).
8. Replace the "reference" peptides with verified anti-*Klebsiella* positive controls.
