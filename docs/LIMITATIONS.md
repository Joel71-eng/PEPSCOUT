# Limitations (ten plain bullets)

1. **Predictions are hypotheses, never results.** No value in PepScout is an experiment. Laboratory testing with supervision and approval is the only way to learn if a peptide works.
2. **Activity is scored by simple models.** The built-in activity score is a charge baseline plus a small descriptor model (and Macrel if installed). They find charge and hydrophobicity patterns; they do not understand mechanism.
3. **The haemolysis column is a proxy.** It is a heuristic built from hydrophobicity and helical moment. Its agreement with measured haemolysis has not been confirmed yet (see `docs/VALIDATION.md`). Toxicity is not assessed at all; a blank toxicity column is not a safety result.
4. **Fate (environmental breakdown) is not scored.** No cited rules are loaded, so its weight is 0. Detectability is NA until reference proteomes are supplied.
5. **Gut survival is a count of protease cut sites** from simplified rules. The cyclic-peptide discount (0.25) is an assumption with only qualitative support; the report shows how the ranking changes at 0.1 and 0.5.
6. **Public MIC data are patchy.** Values come from different labs, strains and methods, mostly reference strains. The Klebsiella panel covers the species, not one resistant type, and the E. coli panel is a counter-screen.
7. **The 16 uM activity cut-off is a judgement call.** The benchmark reports 8, 16 and 32 uM so you can see how much the answer depends on it.
8. **Benchmarks are only as good as the split.** We split by similarity cluster and bootstrap whole clusters, but close relatives can still sit on both sides. Small test sets give wide intervals.
9. **The cost table is arithmetic, not a price.** Titre, recovery and dose are assumptions for illustration; doses are not clinical doses.
10. **Peptides only.** Sequences up to 100 standard amino acids. No structure, docking, resistance-evolution or formulation modelling. Downloads from DBAASP and APD depend on those sites and on their terms.
