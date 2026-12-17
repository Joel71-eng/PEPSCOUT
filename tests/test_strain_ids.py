"""Regression: two strains of one peptide must not share an id (the id slug is shortened)."""
import csv

from pepscout.config import load_config
from pepscout.dataprep import clean_raw
from pepscout.benchmark import load_dataset

HEADER = "sequence,organism,strain,mic_value,unit,assay_medium,reference,source_db,retrieval_date,licence,modifications,cyclic\n"


def test_strains_get_unique_ids_and_correct_join(tmp_path):
    raw = tmp_path / "raw.csv"
    seq = "KWKLFKKIGAVLKVLTTG"
    rows = [
        f"{seq},Klebsiella pneumoniae ATCC 700603,,4,uM,,r1,DBAASP,2026-12-16,t,,\n",
        f"{seq},Klebsiella pneumoniae ATCC 13883,,64,uM,,r1,DBAASP,2026-12-16,t,,\n",
    ]
    raw.write_text(HEADER + "".join(rows))
    out = tmp_path / "clean"
    clean_raw(raw, load_config("klebsiella"), out)
    clean = list(csv.DictReader(open(out / "peptides_clean.csv")))
    assert len({r["id"] for r in clean}) == 2
    joined = load_dataset(out / "peptides_clean.csv", out / "labels.csv")
    by = {r["organism"]: (r["active"], r["mic_um"]) for r in joined}
    assert by["Klebsiella pneumoniae ATCC 700603"] == (1, 4.0)
    assert by["Klebsiella pneumoniae ATCC 13883"] == (0, 64.0)


def test_simple_ids_unchanged(tmp_path):
    raw = tmp_path / "raw.csv"
    raw.write_text(HEADER + "KWKLFKKIGAVLKVLTTG,Klebsiella pneumoniae,,4,uM,,r1,DBAASP,2026-12-16,t,,\n")
    clean_raw(raw, load_config("klebsiella"), tmp_path / "c")
    ids = [r["id"] for r in csv.DictReader(open(tmp_path / "c" / "peptides_clean.csv"))]
    assert ids[0].endswith("_klebsiellapn") and ids[0].count("_") == 1
