"""Cross-check PepScout descriptors against Biopython on a list of peptides.

    pip install biopython
    python scripts/crosscheck_descriptors.py data/library/yours.csv

Expected agreement (record the actual numbers in docs/VALIDATION.md):
  GRAVY             should match exactly (both use Kyte-Doolittle).
  Molecular weight  should match within ~0.5 Da (residue mass tables differ slightly).
  Charge            will DIFFER: ours is a crude neutral-pH count (K,R,H=0.1,D,E);
                    Biopython uses Henderson-Hasselbalch with termini. Report the
                    correlation, not equality.
"""
import math
import sys

from pepscout.seqio import read_file
from pepscout import features as F

try:
    from Bio.SeqUtils.ProtParam import ProteinAnalysis
except ImportError:
    sys.exit("Biopython not installed: pip install biopython")


def pearson(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    sa = math.sqrt(sum((x - ma) ** 2 for x in a))
    sb = math.sqrt(sum((y - mb) ** 2 for y in b))
    return float("nan") if sa == 0 or sb == 0 else sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb)


def main(path):
    recs = read_file(path).records
    rows = []
    for r in recs:
        pa = ProteinAnalysis(r.sequence)
        rows.append((r.id, F.gravy(r.sequence) - pa.gravy(), F.molecular_weight(r.sequence) - pa.molecular_weight(),
                     F.net_charge(r.sequence), pa.charge_at_pH(7.0)))
    print(f"{'id':<18}{'dGRAVY':>9}{'dMW (Da)':>10}{'ours z':>8}{'Bio z(7.0)':>12}")
    for i, g, m, z1, z2 in rows:
        print(f"{i[:17]:<18}{g:>9.4f}{m:>10.3f}{z1:>8.2f}{z2:>12.2f}")
    print(f"\nmax |dGRAVY| = {max(abs(r[1]) for r in rows):.4f}   max |dMW| = {max(abs(r[2]) for r in rows):.3f} Da")
    if len(rows) > 2:
        print(f"charge correlation (Pearson r) = {pearson([r[3] for r in rows], [r[4] for r in rows]):.3f}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "pepscout/data/example_library.csv")
