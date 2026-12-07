# Benchmarks

Regenerate the benchmark table and plots with one command:

    python benchmarks/run_benchmark.py --panel klebsiella \
        --clean data/clean/peptides_clean.csv --labels data/clean/labels.csv \
        --out benchmarks/results

The split is frozen in `benchmarks/results/split.json` the first time it is created and
never silently re-made. Delete the file to create a new one, and say why in your notes.
No benchmark numbers ship with the repository: they must come from real, licensed data.
Without data, `pepscout demo-benchmark` exercises the pipeline on SYNTHETIC rows (the
numbers mean nothing).
