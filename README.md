---
title: PepScout
sdk: gradio
sdk_version: 6.33.0
app_file: app.py
pinned: false
---

# PepScout

Open, reproducible, **deployment-aware** peptide screening for antimicrobial resistance. It takes a list of peptide sequences and ranks them, and it also asks whether a candidate could realistically be made cheaply by microbes, survive the gut, be flagged for environmental breakdown, and be detected if misused.

> **A prediction is a hypothesis, never a result.** Every number PepScout prints is a computation, a model prediction or a heuristic flag. None is an experimental result. Laboratory work needs supervision and approval from your institution's biosafety process. See [docs/RESPONSIBLE_USE.md](docs/RESPONSIBLE_USE.md).

Working name from the developer manual; rename freely. Status: **0.1.0.dev0**, built for the Imagination Competition software entry. Tag `v0.1.0` at code freeze.

## Technology stack

| Layer | Choice |
|---|---|
| Language | Python 3.10+ (developed on 3.13) |
| Core | **Pure standard library** (features, rules, ranking, split, metrics, reports) |
| Config | YAML (`PyYAML`) with citations; scientific choices live here, not in code |
| Tests | `pytest` (121 tests; `scikit-learn` cross-checks the metrics; a live Macrel test runs only if Macrel is installed) |
| Optional | `gradio` web app; `macrel` external predictor; `biopython` cross-check |
| Outputs | CSV, offline HTML report (no external requests), SVG plots, JSON provenance |

## What to install

You need **Python 3.10 or newer** and `git`. Nothing else is required to run the core.

```bash
git clone <your-repo-url> pepscout && cd pepscout
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e .                     # core: only PyYAML
pip install -e ".[dev]"              # + pytest and scikit-learn (to run the tests)
```

| Extra | Command | Gives you |
|---|---|---|
| `dev` | `pip install -e ".[dev]"` | pytest, scikit-learn |
| `app` | `pip install -e ".[app]"` | Gradio web interface |
| `validate` | `pip install -e ".[validate]"` | Biopython for `scripts/crosscheck_descriptors.py` |
| `all` | `pip install -e ".[all]"` | the three above |
| Macrel | `pip install macrel` | optional external activity and haemolysis predictor (check its licence first) |

Prefer exact pins? `pip install -r requirements.txt` (core), `requirements-dev.txt` (tests), `requirements-app.txt` (web app).

## Quickstart (five minutes)

```bash
python -m pytest                      # expect "120 passed, 1 skipped" with the dev extra installed
                                      # (core-only install: "118 passed, 3 skipped"; the skips are optional checks)
pepscout example --out results/example
```

Open `results/example/report.html` in a browser. That reproduces the **worked example**: reference peptides, scrambled negative controls, random variants of one template and a cyclotide (kalata B1), screened with the Klebsiella config. Running it twice with the same seed gives byte-identical CSV, HTML and SVG.

Screen your own peptides:

```bash
pepscout screen my_peptides.csv --panel klebsiella --out results/mine
```

Input can be a CSV (`id,sequence` plus optional `source,organism,cyclic,role`), a FASTA file, or plain text with one sequence per line (`SEQUENCE` or `id,SEQUENCE`). Bad lines are reported with line numbers and the batch carries on.

## Commands

| Command | What it does |
|---|---|
| `pepscout screen INPUT --panel klebsiella --out DIR` | Screen and rank. Writes `results.csv`, `report.html`, `provenance.json` (and `issues.txt` if any input was rejected). Options: `--reference human.fasta` (repeatable), `--seed`, `--config my.yaml`, `--cache-dir`. |
| `pepscout example --out DIR` | The worked example with controls and a trade-off plot. |
| `pepscout prepare-data RAW.csv --panel klebsiella --out data/clean` | Clean a raw MIC table into `peptides_clean.csv`, `labels.csv`, `cleaning_report.json`. |
| `pepscout benchmark --clean ... --labels ... --out benchmarks/results` | Cluster split, frozen `split.json`, metrics with bootstrap intervals, breakdowns, failure lists, ROC and precision-at-k plots. Also: `python benchmarks/run_benchmark.py ...` |
| `pepscout demo-benchmark --out DIR` | The same pipeline on **synthetic** data. Tests that it runs; the numbers mean nothing. |
| `pepscout check --panel klebsiella` | Which predictors are available; which settings are still unconfirmed proposals. |
| `pepscout panels` | List packaged panels (`klebsiella`, `ecoli`). |
| `pepscout app` | Launch the web interface (needs the `app` extra). Also `python app.py`. |

`python -m pepscout ...` works too.

## Web app

```bash
pip install -e ".[app]"
pepscout app            # opens http://127.0.0.1:7860
```

Workflow: **Data** (download from DBAASP or APD3 with the manual's filters shown, upload your own CSV/TSV/FASTA, or use the SYNTHETIC demo) → **Inspect** (tiles, charts, preview, choose samples) → **Screen** (animated progress) → **Results** (ranked table, charts, one-peptide view) → **Suggest** (safety-constrained variants; never raises predicted haemolysis) → **Report** (one offline HTML file with plots, plain-language implications, ranking and tool cross-checks).

Notes:
- DBAASP and APD3 downloads need internet access to those sites. The DBAASP response format is not yet verified live: press **Test connection** in Data; if it fails, use **Upload**. Cite APD3 or DBAASP when you use their data; check their terms.
- Optional cross-check: `pip install modlamp` (or `pip install "pepscout[crosscheck]"`) adds a modlAMP comparison to the report.
- Every output says "predicted". A prediction is a hypothesis, never a result. Thresholds marked PROPOSAL [J] await the science lead.
- Nothing is stored beyond the current run. Hosting: create a Gradio Space and push this repository (`app.py` is the entry point).

## Using Macrel

```bash
pip install macrel
pepscout check --config my_panel.yaml
```

`my_panel.yaml`:

```yaml
panel: klebsiella_with_macrel
organism_match: ["klebsiella pneumoniae"]
predictors:
  activity_primary: macrel
  activity: [charge-baseline, macrel]
  haemolysis: [haemolysis-proxy, macrel]
```

If Macrel is missing or crashes, its column is marked unavailable with a reason and the run continues using the charge baseline. The wrapper was checked against Macrel 1.6.1 ([docs/VALIDATION.md](docs/VALIDATION.md)). **Check Macrel's licence before redistributing anything.**

## What each module does

Full table in [docs/MODULES.md](docs/MODULES.md).

```
input -> seqio (validate) -> features -> predictors -> liability -> producibility -> fate -> detect
      -> ranking (Pareto, weighted, sensitivity, diverse shortlist) -> report (CSV, HTML, JSON)
```

`seqio` input validation · `features` charge, GRAVY, moment, mass · `liability` protease cut-site map · `producibility` design-for-production score and litres of culture per course · `fate` cited-rule design flag (no rules ship) · `detect` unique tryptic fragments · `predictors/` baseline, haemolysis proxy, small logistic model, cache, Macrel · `ranking` · `split` cluster-aware split · `evaluate` metrics with bootstrap intervals · `dataprep` MIC cleaning · `benchmark` · `report` / `plots` / `provenance` · `config` + `configs/`.

## Project layout

```
pepscout/
  pepscout/            package (modules above; configs/*.yaml; data/example_library.csv)
  tests/               121 tests, about 3 seconds
  benchmarks/          run_benchmark.py, results/
  data/                raw/ clean/ library/ reference/ + README.md (licences)
  docs/                MODULES, LEARNING_PATH, VALIDATION, RESPONSIBLE_USE, AI_USE
  notebooks/           colab_quickstart.ipynb
  scripts/             crosscheck_descriptors.py
  app.py               Gradio / Hugging Face Spaces entry point
  .github/workflows/   CI: tests, worked-example rerun, synthetic benchmark
```

Deviations from the manual's layout: `io.py` is `seqio.py` (so it cannot shadow the standard library) and the config files live inside the package (`pepscout/configs/`) so they install with it.

## Configuration

Scientific choices are YAML values with a citation entry. `base.yaml` holds the defaults; `klebsiella.yaml` and `ecoli.yaml` override them. **Every default threshold and weight is a proposal** [J] until the science lead confirms it; each report lists the unconfirmed ones. Add a panel by writing a small YAML file and passing `--config`.

- `configs/protease_rules.yaml`: gut protease rules; each needs a citation or loading fails.
- `configs/fate_rules.yaml`: **empty on purpose.** Patterns must come from the wastewater-peptidase literature via the science lead; a rule without a `source` is refused.

## Decisions waiting for the science lead

1. The MIC cut-off that defines "active" (`label_cutoff_um`, currently a proposal of 16 uM).
2. Chymotrypsin: keep the sourced F/Y rule or add W as the manual's starter code does.
3. The fate rules, with citations.
4. Reference proteomes for the uniqueness check.
5. Verified anti-*Klebsiella* positive controls to replace the generic reference peptides. Reference sequences other than magainin 2 were typed from memory and are marked "verify".
6. Which licence the code gets (none is chosen yet) and the licence of every data source ([data/README.md](data/README.md)).

## Known limitations

- With only the charge baseline and haemolysis proxy, scrambled negative controls can outrank their parents. With Macrel they do not (on this example, which is likely in Macrel's training data, so it is not independent evidence).
- The haemolysis proxy and the gut-liability score are crude heuristics, not validated predictors.
- No real benchmark numbers ship: they must come from real, licensed, cleaned Klebsiella data.
- Predictors are skewed towards *E. coli*; MIC labels differ between assays.

## Contributing

Run `python -m pytest` before every push. Add a test whenever you fix a bug. Update [docs/AI_USE.md](docs/AI_USE.md) whenever an AI tool helps, and [docs/VALIDATION.md](docs/VALIDATION.md) whenever you check something.

## Licence

**Not chosen yet.** Decide with the team (for example MIT or Apache-2.0), add a `LICENSE` file, and keep data licences separate in `data/README.md`.
