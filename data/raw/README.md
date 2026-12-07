# data/raw

Put raw MIC tables here (not committed by default; see `.gitignore`).

Required columns: `sequence, organism, mic_value, unit`.
Optional: `strain, assay_medium, reference, source_db, retrieval_date, licence, modifications, cyclic`.

- `mic_value` may be `32`, `>64` or `<2`. Ranges such as `1-4` are dropped, never guessed.
- `unit` may be `uM`, `nM`, `ug/mL` (= mg/L), `mg/mL`.
- Record `source_db`, `retrieval_date` and `licence` for every row. Check each
  database's terms before committing or sharing its data. Do not scrape sites
  that forbid it.

Then run: `pepscout prepare-data data/raw/your_file.csv --panel klebsiella --out data/clean`
