# Changelog

## 0.2.0.dev0 (unreleased)

Interactive app and reporting.

- New app shell: sidebar navigation with icons (Home, Data, Inspect, Screen, Results, Suggest, Report, About), large type, phone layout.
- Data: download from APD3 or DBAASP (manual 9.2 filters shown), upload CSV/TSV/FASTA, or SYNTHETIC demo. Choose samples, import, inspect, then screen. DBAASP live schema is unverified: use "Test connection"; Upload is the fallback.
- Animated screening tracker (progress stages via `on_stage` callback).
- Results: ranked table, charts, one-peptide view (radar, helical wheel, liability strip).
- Suggester: safety-constrained, never raises predicted haemolysis, model reliability checked on cluster-held-out data.
- HTML report builder (`reportgen`): plots with what-it-shows / what-it-means / caution, ranking, sensitivity, candidate cards, tool cross-check (modlAMP optional).
- Scaling: k-mer inverted-index clustering and faster Pareto (50k peptides in about a minute), output identical.
- Dev extra pins pytest below 9.2.

## 0.1.0.dev0 (unreleased)

First scaffold, built from the developer manual (Parts 7 to 14, Appendix B).

- Properties, filters, gut-liability map, producibility score and cost model, fate flag rule engine (no rules shipped), detectability, ranking (Pareto, weighted, sensitivity, diverse shortlist), cluster split, metrics with bootstrap intervals.
- Predictors: charge baseline, haemolysis proxy, small logistic model, cache, Macrel wrapper.
- CLI (`screen`, `example`, `prepare-data`, `benchmark`, `demo-benchmark`, `panels`, `check`, `app`), Gradio app, HTML/CSV/JSON outputs.
- Tests, CI workflow, pinned requirements.

Tag `v0.1.0` at the code freeze (18 December).
