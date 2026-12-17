# AI use declaration

The competition requires every AI tool used to be declared, with what it was used for and who checked the output. **You must be able to explain every line you submit.** Complete the "Checked by" column honestly before submitting; empty rows mean the check has not happened yet.

| Date | Tool | Used for | Checked by |
|---|---|---|---|
| 2026-12-06 | Claude (Anthropic), via Claude Code, model Sonnet 5.5 | Generated the initial repository scaffold, modules, tests, configs and documentation from the developer manual's specification and starter code (Appendix B). Also summarised the manual's technology stack. | _TO COMPLETE: name of the person who read and ran this code_ |
| 2026-12-07 to 2026-12-11 | Claude (Anthropic), Sonnet 5.5 | Built the web app (navigation, data download and upload, plots, suggester, HTML report builder), the scaling fixes, and wired in the science lead's decisions (`Pepscout_science_inputs.pdf`). Wrote the tests for each. | _TO COMPLETE: name of the person who read and ran this code_ |
| 2026-12-12 to 2026-12-16 | Claude (Anthropic), Sonnet 5.5 | Interface changes (expandable charts, phone layout, download panel), real-browser regression checks, wording scrub, evidence scripts (`scripts/make_evidence.py`, `scripts/ui_regression.py`, `scripts/scan_secrets.py`), LIMITATIONS and this file. | _TO COMPLETE: name of the person who read and ran this code_ |

## What the AI did not do

- It did not supply biological facts as findings. Scientific choices are config *proposals* awaiting the science lead.
- It has not run any wet-lab work, and no number in this repository is an experimental result.
- Peptide sequences typed from the model's memory (LL-37, melittin, indolicidin, cecropin A, kalata B1) were removed from the built-in library on 2026-12-11. The only real-peptide sequence left is magainin 2, which is in the manual and is labelled a demo string. Positive controls now come from held-out actives in the data.
- The Macrel wrapper's output parser is tested against a mock of the documented layout. See `docs/VALIDATION.md` for whether it was checked against a real install.

## How to keep this file honest

Add a row whenever you use a code assistant, a chat assistant, or any model for code, text, data or analysis, however small.
