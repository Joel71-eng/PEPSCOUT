# Benchmark results

- `klebsiella/`, `ecoli/`: real DBAASP data retrieved 2026-12-16, MIC cut-off 16 uM, cluster split seed 42, cluster bootstrap 1000.
  Each holds `benchmark/` (metrics, plots, split ids, failures with an AUTO-DESCRIPTION line, provenance) and `clean/` (cleaning report and cut-off sensitivity).
  The cleaned peptide and label tables are **not committed**: DBAASP terms have not been checked for redistribution. Regenerate them with the notebook or `pepscout prepare-data`.
- `synthetic_demo/`: SYNTHETIC data. Numbers there mean nothing.
- Results made before the strain-id fix (16 Dec, first Colab run) were wrong and are not included.
- Reasons for the failures are still to be written by a person (the explanation column starts with AUTO-DESCRIPTION until then).
