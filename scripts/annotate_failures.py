"""Fill the empty `explanation` column of failures_*.csv with a FACTUAL description (never a biological reason).

    python scripts/annotate_failures.py benchmarks/results/klebsiella

Each line states what the data and the tool say: the score, the measured MIC, charge, hydrophobic fraction, length, and
whether the same sequence was measured active or inactive in other strains. It starts with 'AUTO-DESCRIPTION' so nobody
mistakes it for an explanation: a person must still read each case and write the real reason (D3).
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pepscout.benchmark import load_dataset  # noqa: E402
from pepscout.features import describe  # noqa: E402


def main(folder: str) -> int:
    base = Path(folder)
    rows = load_dataset(base / "clean/peptides_clean.csv", base / "clean/labels.csv")
    cutoff = None
    by_seq = {}
    for r in rows:
        by_seq.setdefault(r["sequence"], []).append(r)
    n = 0
    for f in sorted((base / "benchmark").glob("failures_*.csv")):
        data = list(csv.DictReader(open(f, newline="", encoding="utf-8")))
        if not data:
            continue
        for d in data:
            if d["explanation"]:
                continue
            x = describe(d["sequence"])
            others = [r for r in by_seq.get(d["sequence"], []) if r["id"] != d["id"]]
            act = sum(r["active"] for r in others)
            same = f"; same sequence in {len(others)} other strain record(s): {act} active, {len(others) - act} inactive" if others else ""
            kind = "scored high but measured inactive" if d["kind"] == "false_positive" else "scored low but measured active"
            d["explanation"] = (f"AUTO-DESCRIPTION (not a reason): {kind}; score {d['score']}, measured MIC {float(d['mic_um']):.1f} uM in "
                                f"{d['organism']}; length {len(d['sequence'])}, charge {x['charge']:.1f}, hydrophobic fraction "
                                f"{x['hydrophobic_fraction']:.2f}{same}")
            n += 1
        with open(f, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0].keys()), lineterminator="\n")
            w.writeheader()
            w.writerows(data)
    print(f"described {n} failure rows in {base / 'benchmark'}; a person must still write the real reason for each")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "benchmarks/results/klebsiella"))
