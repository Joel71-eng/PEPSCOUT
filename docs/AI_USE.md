# AI use declaration

The competition requires every AI tool used to be declared, with what it was used for and who checked the output. **You must be able to explain every line you submit.** Complete the "Checked by" column honestly before submitting; empty rows mean the check has not happened yet.

| Date | Tool | Used for | Checked by |
|---|---|---|---|
| 2026-12-06 | Claude (Anthropic), via Claude Code, model Sonnet 5.5 | Generated the initial repository scaffold, modules, tests, configs and documentation from the developer manual's specification and starter code (Appendix B). Also summarised the manual's technology stack. | _TO COMPLETE: name of the person who read and ran this code_ |

## What the AI did not do

- It did not supply biological facts as findings. Scientific choices are config *proposals* awaiting the science lead.
- It has not run any wet-lab work, and no number in this repository is an experimental result.
- Reference peptide sequences in `pepscout/data/example_library.csv` (apart from magainin 2, which is in the manual) were written from the model's memory and are marked "verify". Check each against UniProt or APD3 before use.
- The Macrel wrapper's output parser is tested against a mock of the documented layout. See `docs/VALIDATION.md` for whether it was checked against a real install.

## How to keep this file honest

Add a row whenever you use a code assistant, a chat assistant, or any model for code, text, data or analysis, however small.
