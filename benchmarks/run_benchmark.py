"""One command regenerates the benchmark table and plots from the cleaned data.

    python benchmarks/run_benchmark.py --panel klebsiella \
        --clean data/clean/peptides_clean.csv --labels data/clean/labels.csv \
        --out benchmarks/results

Equivalent to: pepscout benchmark ...
"""
import sys

from pepscout.cli import main

if __name__ == "__main__":
    sys.exit(main(["benchmark", *sys.argv[1:]]))
