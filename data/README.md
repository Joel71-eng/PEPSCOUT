# Data and licences

PepScout ships **no real experimental data**. Record every source here before you use or share it.

| Source (database / paper) | Used for | Retrieval date | Licence / terms | May we redistribute? | Checked by |
|---|---|---|---|---|---|
| _example: DBAASP_ | _MIC data_ | _date_ | _read the site's terms_ | _no, until verified_ | _name_ |

Do not commit DBAASP or APD3 exports. Commit the query description, record IDs, retrieval date and cleaning script instead (see `THIRD_PARTY.md`).

Rules (manual Part 9.2, implemented in `pepscout/dataprep.py`):

- Public data only. No personal or health data.
- Check each database's terms before committing or sharing its data. Do not scrape sites that forbid it.
- Keep **code licences** (chosen in the repository root) separate from **data licences** (this file).
- `data/raw`, `data/clean` and `data/reference` are git-ignored by default.

Folders: `raw/` raw MIC tables, `clean/` output of `pepscout prepare-data`, `library/` your peptide libraries, `reference/` reference proteomes (FASTA).
