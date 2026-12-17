# Modules and data flow

```
input (paste / CSV / FASTA)
  -> seqio       validate and clean ------------> issues list (line numbers)
  -> features    charge, GRAVY, moment, mass
  -> predictors  baseline + wrapped tools (cached) -> predicted activity, haemolysis, toxicity
  -> liability   -> producibility -> fate -> detect
  -> ranking     Pareto + weighted + sensitivity + diverse shortlist
  -> report      results.csv, report.html, provenance.json
```

| Module | What it does | Key point |
|---|---|---|
| `seqio.py` | Reads pasted text, CSV, FASTA; validates; reports bad line numbers and carries on. | Named `seqio` (the manual says `io`) so it never shadows the standard library. Rejects >100 residues: "this tool is for peptides". |
| `features.py` | Length, mass, net charge, GRAVY, hydrophobic fraction, hydrophobic moment; MIC unit conversion. | Charge is a crude neutral-pH count with no termini. |
| `liability.py` | Protease cut sites -> per-position string (`..T..C...`) and sites-per-residue score. | Rules are loaded from `configs/protease_rules.yaml`; each needs a citation. A crude proxy, never "stability". |
| `producibility.py` | Weighted design-for-production score (length, cysteines, hydrophobicity, forbidden motifs, fusion efficiency) and litres of culture per course. | All thresholds are config proposals. Matches the manual's worked example (7.8 L). |
| `fate.py` | Rule engine: counts configured, cited patterns; category favourable / neutral / unfavourable. | Refuses any rule without a source. **No rules ship.** Output is a design flag, never a degradation prediction. |
| `detect.py` | In-silico tryptic digest, keeps 7-20 residue fragments, checks uniqueness against reference proteomes. | Ile and Leu are treated as identical (isobaric in mass spectrometry). Without a reference, uniqueness is reported as "not checked". |
| `predictors/` | `Predictor` interface; `ChargeBaseline`; `HaemolysisProxy`; `LogisticDescriptorModel`; `CachedPredictor`; Macrel wrapper. | A missing or crashing tool marks its column unavailable with a reason; the run continues. |
| `ranking.py` | Pareto front, weighted rank (weights from config), sensitivity table, max two per cluster in the shortlist. | Ties are broken by id so output is deterministic. |
| `split.py` | k-mer Jaccard clustering, then whole-cluster train/test split. | Prevents train/test leakage. |
| `evaluate.py` | AUROC, MCC, precision, recall, precision at top k, bootstrap intervals, ROC points. | Pure Python; cross-checked against scikit-learn in the tests. Tied scores in precision-at-k are averaged, not broken by input order. |
| `dataprep.py` | Cleans raw MIC tables into `peptides_clean.csv`, `labels.csv`, `cleaning_report.json` (manual 9.2). | Ranges are dropped; one-sided values (`>64`) are only used when they settle the label; geometric mean for duplicates. |
| `benchmark.py` | Cluster split, frozen `split.json`, metrics with intervals, breakdowns, ten worst failures, ROC and precision-at-k plots, summary. | The summary ends with a section **humans must write**. |
| `report.py`, `plots.py` | CSV, offline HTML (no external requests), SVG plots, JSON provenance. | Fixed disclaimer top and bottom. Reruns are byte-identical. |
| `provenance.py` | Version, git commit, seed, config and input hashes, predictor versions, unconfirmed proposals. | Only the timestamp differs between identical runs. |
| `config.py` + `configs/` | Merges `base.yaml` with a panel file; validates; hashes. | Add a pathogen by adding a small YAML file. |
| `controls.py`, `example.py` | Scrambled negative controls, random conservative variants, the worked example. | No mode optimises harm. |
| `demo.py` | **Synthetic** raw data, to test the pipeline. | Every number from it is meaningless as science, and the outputs say so. |
| `cli.py`, `app.py`, `api.py` | Command line, Gradio app, shared helpers. | The web app stores nothing. |

## Add a new pathogen panel

Create `my_panel.yaml` containing only what differs from `base.yaml` (at least `panel`, `organism_match`), then pass `--config my_panel.yaml`.

## Add a new predictor

Subclass `pepscout.predictors.Predictor` (`name`, `version`, `target`, `predict`), register the name in `predictors/registry.py`, and list it under `predictors:` in the config. Scores must be in [0, 1], higher = more likely active (or, for haemolysis and toxicity, more likely harmful).

## Add a gut protease

Add an entry with `after`, optional `blocked_by_next` and a **citation** to `configs/protease_rules.yaml`.

## Added in 0.2.0

`datasets` (upload and cleaning), `sources` (APD3/DBAASP), `suggest`, `charts` (SVG), `reportgen` (HTML report), `crosscheck` (modlAMP), `webflow` (app logic, no Gradio), `theme` (icons, CSS), `app` (interface).

`validate_haemolysis` (proxy vs measured haemolysis, recalibration). Controls from data: `datasets.heldout_actives`. Cost table: `producibility.cost_scenarios`. MIC cut-off sensitivity and cluster bootstrap: `benchmark`, `evaluate`.
