# Changelog

## 0.1.0 (release candidate, 2026-12-16)

The 0.2.x development entries below are folded into the first tagged release, v0.1.0 (code freeze 18 December: bug fixes only after that).

- Phone fixes after real-device testing: the Results tab "One peptide" had become unreachable on phones; tab names shortened (Table, Charts, Peptide) and the forced no-wrap override removed. Full UI regression checked at 360 px and 1280 px (39 checks each, `scripts/ui_regression.py`).
- Panel shown as "Klebsiella pneumoniae (all strains)" and "Escherichia coli (counter-screen)".
- Wording: "safe" and "ESBL" removed; every results page, report and CLI run names each predictor and version.

## 0.2.2.dev0

Practical interface changes.

- Every chart has **Expand** (full-screen viewer with zoom, scroll, Esc to close) and **Save SVG**; the standalone report's charts also expand.
- Phone layout: the page no longer widens past the screen; wide tables and charts scroll inside their own box; tabs scroll sideways.
- Big download/upload panel: progress ring (or spinning ring when the length is unknown), a sentence saying what is happening, phase chips, elapsed time and time left, and a **Cancel** button that stops the download.
- No 400-peptide cap: type any number of peptides to fetch, or tick "All available". A dropped connection keeps the peptides already read. The sample-size box accepts any number up to the web ceiling (50,000; raise with the `PEPSCOUT_MAX_PEPTIDES` environment variable on a bigger machine).

## 0.2.0.dev0

Interactive app and reporting.

- New app shell: sidebar navigation with icons (Home, Data, Inspect, Screen, Results, Suggest, Report, About), large type, phone layout.
- Data: download from APD3 or DBAASP (manual 9.2 filters shown), upload CSV/TSV/FASTA, or SYNTHETIC demo. Choose samples, import, inspect, then screen. DBAASP live schema is unverified: use "Test connection"; Upload is the fallback.
- Animated screening tracker (progress stages via `on_stage` callback).
- Results: ranked table, charts, one-peptide view (radar, helical wheel, liability strip).
- Suggester: safety-constrained, never raises predicted haemolysis, model reliability checked on cluster-held-out data.
- HTML report builder (`reportgen`): plots with what-it-shows / what-it-means / caution, ranking, sensitivity, candidate cards, tool cross-check (modlAMP optional).
- Scaling: k-mer inverted-index clustering and faster Pareto (50k peptides in about a minute), output identical.
- Dev extra pins pytest below 9.2.
- Science decisions wired in (December 2026): fate unscored (weight 0); detectability NA and excluded without a proteome; decided weights and sensitivity sets; controls from data only (memory-typed peptides removed); chymotrypsin W flag; SUMO default and optional TEV/enterokinase/factor Xa motifs; separate cyclic filter profile with an oxidative-folding flag; cost scenario table; cluster-level bootstrap, training-split operating threshold and top-10% rule for small test sets; MIC cut-off sensitivity; `pepscout validate-haemolysis`; toxicity reads "not assessed"; panel renamed `klebsiella` (all strains); MIT licence and THIRD_PARTY.md.

## 0.1.0.dev0 (unreleased)

First scaffold, built from the developer manual (Parts 7 to 14, Appendix B).

- Properties, filters, gut-liability map, producibility score and cost model, fate flag rule engine (no rules shipped), detectability, ranking (Pareto, weighted, sensitivity, diverse shortlist), cluster split, metrics with bootstrap intervals.
- Predictors: charge baseline, haemolysis proxy, small logistic model, cache, Macrel wrapper.
- CLI (`screen`, `example`, `prepare-data`, `benchmark`, `demo-benchmark`, `panels`, `check`, `app`), Gradio app, HTML/CSV/JSON outputs.
- Tests, CI workflow, pinned requirements.

Tag `v0.1.0` at the code freeze (18 December).

### 0.1.0 final-delivery additions (2026-12-16)
- `prepare-data` and `demo-benchmark` write `cutoff_sensitivity.csv` (8/16/32 uM).
- New scripts: `make_evidence.py` (T2/T3/T4), `scan_secrets.py` (D10), `ui_regression.py` (39 UI checks), `make_numbers_sheet.py`.
- New files: docs/LIMITATIONS.md, docs/architecture.png, NUMBERS_SHEET.md, FINAL_REPORT.md, 00_README_FIRST.txt.

### 0.1.0 fixes after the first real-data run (2026-12-17)
- **Bug fix (dataprep):** ids were `<sequence hash>_<12-letter organism slug>`, so two strains of one peptide (for example "Klebsiella pneumoniae ATCC 700603" and "... ATCC 13883") shared an id. `load_dataset` then joined every label to the last strain's MIC and organism, and the benchmark kept one arbitrary row per id. Ids are now unique per (sequence, organism); ids without a collision are unchanged. Real-data benchmark numbers produced before this fix must not be quoted. Test: tests/test_strain_ids.py.
- Phone layout: every row of controls stacks into one full-width column (the "how many peptides" row was squeezed into four narrow columns); the Get-data row is split in two.
- `scripts/make_evidence.py` and the Colab notebook hash provenance.json without its `timestamp_utc` line (the only field allowed to differ between runs); the earlier comparison failed when two runs fell in different seconds.
- New `scripts/annotate_failures.py` (factual AUTO-DESCRIPTION line for each worst false positive/negative; a person still writes the reason) and numbers-sheet fixes (organism summary, distinct peptides, records vs peptides).
- Colab notebook: cyclotide taken from a UniProt accession, Google Drive cache for downloaded data.

### 0.1.0 site and hosting (2026-12-17)
- Installable site in `docs/` (index.html, manifest, service worker, icons, offline page, example report); `docs/HOSTING.md`.
- App footer links (Gradio, API, Settings) hidden; About page credits Gradio and the host; `pwa=True` set explicitly.
- `heldout_actives` offers one control per distinct sequence (strain records repeat a peptide). Real-data results from the 16/17 Dec Colab runs added: benchmarks/results/{klebsiella,ecoli} (without the cleaned data tables: terms not yet checked), examples/klebsiella_real, evidence/, NUMBERS_SHEET_*.md.

### 0.1.0 Colab GitHub operations (2026-12-17)
- Colab notebook Part 8: clone, history secret scan, sync, commit, push, tag, source zip, GitHub release, Pages; all off by default; writes git_record.json (commit/tag hashes).
- `scripts/scan_secrets.py --history` scans every commit of a clone.
- `.gitignore`: real benchmark results are now committed (the old `results/` pattern also hid `benchmarks/results`); cleaned third-party data tables stay ignored.
