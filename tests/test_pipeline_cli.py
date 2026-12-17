import csv
import hashlib
import json

import pytest

from pepscout import api
from pepscout.cli import main
from pepscout.dataprep import clean_raw, parse_mic, to_um
from pepscout.demo import make_synthetic_raw
from pepscout.example import run_example
from pepscout.messages import DISCLAIMER
from pepscout.predictors import Predictor

TEXT = "magainin2,GIGKFLHSAKKFGKAFVGEIMNS\nbad,AXXK\nlong,KKKKLLLLKKKKLLLLKKKK\nshort,KR\n"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_screen_text_end_to_end():
    r = api.screen_text(TEXT, "klebsiella")
    assert {x["id"] for x in r.rows} == {"magainin2", "long", "short"}
    assert r.provenance["counts"]["records_rejected"] == 1
    row = next(x for x in r.rows if x["id"] == "magainin2")
    assert row["rank"] is not None and row["pred_toxicity"] is None
    assert "pred_toxicity" in r.columns  # mandatory NA column
    short = next(x for x in r.rows if x["id"] == "short")
    assert short["passes_filters"] is False and "length" in short["filter_notes"]


def test_acceptance_twenty_peptides_well_under_two_minutes():
    """Manual 7.4 test 1: twenty peptides end to end in under two minutes (we expect well under one second)."""
    import time
    seqs = ["GIGKFLHSAKKFGKAFVGEIMNS", "KWKLFKKIEKVGQNIRDGIIKAGPAVAVVGQATQIAK", "LLGDFFRKSKEKIGKEFKRIVQRIKDFLRNLVPRTES",
            "GIGAVLKVLTTGLPALISWIKRKRQQ", "ILPWKWPWWPWRR"] * 4
    text = "\n".join(f"p{i},{s}" for i, s in enumerate(seqs))
    start = time.perf_counter()
    r = api.screen_text(text, "klebsiella")
    assert len(r.rows) == 20 and time.perf_counter() - start < 120


def test_objectives_in_unit_interval_and_ranks_consecutive():
    r = api.screen_text(TEXT, "ecoli")
    for row in r.rows:
        for k in ("activity", "safety", "producibility", "gut_liability"):
            assert 0 <= row[f"obj_{k}"] <= 1
        assert row["obj_fate"] is None and row["obj_detectability"] is None   # unscored / NA
    assert [x["rank"] for x in r.rows] == list(range(1, len(r.rows) + 1))


def test_empty_input_does_not_crash():
    r = api.screen_text("", "klebsiella")
    assert r.rows == []


def test_exclude_mode_drops_failures_from_ranking():
    from pepscout.config import load_config
    cfg = load_config("klebsiella", overrides={"filter_mode": "exclude"})
    r = api.screen_text(TEXT, cfg)
    short = next(x for x in r.rows if x["id"] == "short")
    assert short["rank"] is None and short["weighted_score"] is None


def test_shortlist_respects_filters_roles_and_cluster_cap():
    text ="\n".join(f"p{i},{s}" for i, s in enumerate(
        ["GIGKFLHSAKKFGKAFVGEIMNS", "GIGKFLHSAKKFGKAFVGEIMNT", "GIGKFLHSAKKFGKAFVGEIMNA",
         "KWKLFKKIEKVGQNIRDGIIKAGPAV", "RRLLRRLLRRLLRRLLRR"]))
    res = api.screen_text(text, "klebsiella")
    members = {}
    for row in res.rows:
        members.setdefault(row["cluster"], []).append(row)
    for rows in members.values():
        assert sum(r["shortlist"] for r in rows) <= 2
    assert all(next(x for x in res.rows if x["id"] == i)["passes_filters"] for i in res.shortlist)


class Boom(Predictor):
    name, version, target = "boom", "1", "activity"

    def predict(self, sequences):
        raise RuntimeError("tool crashed")


class Missing(Predictor):
    name, version, target = "ghost", "1", "haemolysis"

    def available(self):
        return False, "not installed"

    def predict(self, sequences):  # pragma: no cover
        raise AssertionError


def test_missing_or_crashing_tools_never_stop_the_run():
    from pepscout.config import load_config
    from pepscout.pipeline import screen
    from pepscout.predictors import ChargeBaseline
    from pepscout.seqio import parse_text
    cfg = load_config("klebsiella")
    preds = {"activity": [Boom(), ChargeBaseline()], "haemolysis": [Missing()], "toxicity": []}
    res = screen(parse_text("a,GIGKFLHSAKKFGKAFVGEIMNS").records, cfg, predictors=preds)
    assert res.rows[0]["pred_activity_boom"] is None
    assert any("boom" in n and "unavailable" in n for n in res.notes)
    assert any("ghost" in n for n in res.notes)
    assert res.rows[0]["obj_safety"] == 0.5  # neutral, because no harm predictor ran
    assert res.rows[0]["obj_activity"] > 0  # fell back to charge baseline


def test_outputs_and_html_content(tmp_path):
    r = api.screen_text(TEXT, "klebsiella")
    paths = api.save_outputs(r, tmp_path)
    assert {"csv", "html", "provenance", "issues"} <= set(paths)
    html = paths["html"].read_text(encoding="utf-8")
    from html import escape
    assert escape(DISCLAIMER) in html and "Predicted, not measured" in html
    assert "http://" not in html.replace("http://www.w3.org/2000/svg", "")
    assert "https://" not in html and "<script" not in html
    prov = json.loads(paths["provenance"].read_text())
    for key in ("pepscout_version", "git_commit", "seed", "config_hash", "input_sha256", "predictors", "weights_used"):
        assert key in prov
    with open(paths["csv"], newline="") as fh:
        assert len(list(csv.DictReader(fh))) == 3


def test_html_escapes_user_text():
    r = api.screen_text("<script>alert(1)</script>,GIGKFLHSAKKFGKAFVGEIMNS", "klebsiella")
    from pepscout.report import render_html
    assert "<script>alert" not in render_html(r)


def test_reruns_are_byte_identical(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    run_example(a, "klebsiella", seed=42)
    run_example(b, "klebsiella", seed=42)
    for name in ("results.csv", "report.html", "tradeoff.svg", "controls_summary.csv"):
        assert sha(a / name) == sha(b / name), name
    pa, pb = (json.loads((d / "provenance.json").read_text()) for d in (a, b))
    pa.pop("timestamp_utc"), pb.pop("timestamp_utc")
    assert pa == pb


def test_different_seed_changes_controls(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    run_example(a, "klebsiella", seed=1)
    run_example(b, "klebsiella", seed=2)
    assert sha(a / "results.csv") != sha(b / "results.csv")


def test_example_structure(tmp_path):
    res = run_example(tmp_path, "klebsiella", n_variants=4)
    roles = {r["role"] for r in res.rows}
    assert {"reference", "negative_control", "variant", "test_case"} <= roles
    assert all(not r["shortlist"] for r in res.rows if r["role"] == "negative_control")
    assert (tmp_path / "controls_summary.csv").exists()


# ---------------- data preparation ----------------
def test_parse_mic_and_units():
    assert parse_mic("32") == ("", 32.0)
    assert parse_mic(">64") == (">", 64.0)
    assert parse_mic("≤2") == ("<", 2.0)
    assert parse_mic("1-4") is None and parse_mic("n/a") is None
    assert to_um(1, "ug/mL", "G" * 10) == pytest.approx(1 / (57.0519 * 10 + 18.0153) * 1000)
    assert to_um(5, "uM", "GGGG") == 5 and to_um(1, "furlongs", "GGGG") is None


RAW = (
    "sequence,organism,strain,mic_value,unit,source_db,retrieval_date,licence,modifications,cyclic\n"
    "GIGKFLHSAKKFGKAFVGEIMNS,Klebsiella pneumoniae,s1,8,uM,DB1,2026-01-01,CC0,,no\n"
    "GIGKFLHSAKKFGKAFVGEIMNS,Klebsiella pneumoniae,s2,32,uM,DB1,2026-01-01,CC0,,no\n"
    "GIGKFLHSAKKFGKAFVGEIMNS,Escherichia coli,s3,>64,uM,DB1,2026-01-01,CC0,,no\n"
    "KWKLFKKIEKVGQNIRDGIIKAGPAVAVVGQATQIAK,Klebsiella pneumoniae,s1,>8,uM,DB1,2026-01-01,CC0,,no\n"
    "KWKLFKKIEKVGQNIRDGIIKAGPAVAVVGQATQIAK,Escherichia coli,s1,1-4,uM,DB1,2026-01-01,CC0,,no\n"
    "GLPVCGETCVGGTCNTPGCTCSWPVCTRN,Klebsiella pneumoniae,s1,2,uM,DB1,2026-01-01,CC0,,yes\n"
    "AXXK,Klebsiella pneumoniae,s1,2,uM,DB1,2026-01-01,CC0,,no\n"
    "GIGAVLKVLTTGLPALISWIKRKRQQ,Klebsiella pneumoniae,s1,<32,uM,DB1,2026-01-01,CC0,D-amino acids,no\n"
    "ILPWKWPWWPWRR,Klebsiella pneumoniae,s1,4,uM,DB1,2026-01-01,CC0,,no\n"
    "ILPWKWPWWPWRR,Klebsiella pneumoniae,s1,<2,uM,DB1,2026-01-01,CC0,,no\n"
)


def test_clean_raw_rules(tmp_path):
    from pepscout.config import load_config
    raw = tmp_path / "raw.csv"
    raw.write_text(RAW)
    rep = clean_raw(raw, load_config("klebsiella"), tmp_path / "out")
    assert rep["rows_in"] == 10
    assert rep["rows_dropped"] == {"mic_range_or_unreadable": 1, "modified_or_cyclic": 2,
                                   "non_standard_or_empty_sequence": 1}
    clean = {(r["sequence"][:6], r["organism"]): r for r in csv.DictReader(open(tmp_path / "out" / "peptides_clean.csv"))}
    kleb = clean[("GIGKFL", "Klebsiella pneumoniae")]
    assert kleb["n_measurements"] == "2" and float(kleb["mic_um"]) == pytest.approx(16.0)  # geometric mean of 8, 32
    labels = {r["id"]: int(r["active"]) for r in csv.DictReader(open(tmp_path / "out" / "labels.csv"))}
    assert labels[kleb["id"]] == 1           # 16 uM <= cutoff 16
    # ">8" does not settle the label at cutoff 16 -> not labelled; E. coli rows are not in this panel
    assert rep["ambiguous_one_sided_not_labelled"] == 1
    assert rep["labelled_rows"] == 2 and rep["licences"] == ["CC0"] and rep["source_dbs"] == ["DB1"]


def test_geometric_mean_beats_arithmetic_for_duplicates(tmp_path):
    from pepscout.config import load_config
    raw = tmp_path / "r.csv"
    raw.write_text("sequence,organism,mic_value,unit\nGIGKFLHSAKKF,Klebsiella pneumoniae,2,uM\n"
                   "GIGKFLHSAKKF,Klebsiella pneumoniae,128,uM\n")
    clean_raw(raw, load_config("klebsiella"), tmp_path / "o")
    row = next(csv.DictReader(open(tmp_path / "o" / "peptides_clean.csv")))
    assert float(row["mic_um"]) == pytest.approx(16.0)


# ---------------- CLI ----------------
def test_cli_screen_and_errors(tmp_path, capsys):
    inp = tmp_path / "in.csv"
    inp.write_text("id,sequence\na,GIGKFLHSAKKFGKAFVGEIMNS\nb,KWKLFKKIEKVGQNIRDGIIKAGPAV\n")
    assert main(["screen", str(inp), "--panel", "klebsiella", "--out", str(tmp_path / "o")]) == 0
    out = capsys.readouterr().out
    assert "PREDICTED" in out and DISCLAIMER in out
    assert (tmp_path / "o" / "results.csv").exists()
    assert main(["screen", str(tmp_path / "missing.csv")]) == 2
    empty = tmp_path / "e.csv"
    empty.write_text("id,sequence\nx,AXK\n")
    assert main(["screen", str(empty), "--out", str(tmp_path / "e")]) == 2
    assert main(["screen", str(inp), "--panel", "nope"]) == 2


def test_cli_panels_check_version(capsys):
    assert main(["panels"]) == 0 and "klebsiella" in capsys.readouterr().out
    assert main(["check", "--panel", "ecoli"]) == 0
    assert "fate rules loaded: 0" in capsys.readouterr().out
    with pytest.raises(SystemExit) as e:
        main(["--version"])
    assert e.value.code == 0


def test_demo_benchmark_end_to_end_and_frozen_split(tmp_path, capsys):
    assert main(["demo-benchmark", "--out", str(tmp_path), "--n-boot", "100"]) == 0
    out = capsys.readouterr().out
    assert "SYNTHETIC" in out
    b = tmp_path / "benchmark"
    for name in ("metrics.csv", "breakdown.csv", "roc.svg", "precision_at_k.svg", "split.json",
                 "benchmark_summary.md", "provenance.json"):
        assert (b / name).exists(), name
    summary = (b / "benchmark_summary.md").read_text()
    assert "SYNTHETIC DEMO DATA" in summary and "HUMANS MUST WRITE" in summary
    split = json.loads((b / "split.json").read_text())
    assert not set(split["train"]) & set(split["test"])
    assert (b / "failures_charge-baseline.csv").exists()
    first = (b / "split.json").read_text()
    assert main(["demo-benchmark", "--out", str(tmp_path), "--n-boot", "100"]) == 0
    assert (b / "split.json").read_text() == first  # frozen, not re-split


def test_synthetic_data_is_labelled_synthetic(tmp_path):
    n = make_synthetic_raw(tmp_path / "s.csv", n_families=10)
    text = (tmp_path / "s.csv").read_text()
    assert n > 10 and "SYNTHETIC" in text and "synthetic" in text


def test_no_toxicity_or_haemolysis_maximising_mode_exists():
    """Responsible-use guard: nothing in the public API offers to push harm scores up."""
    import pepscout.controls as c
    import pepscout.pipeline as p
    names = " ".join(dir(c) + dir(p)).lower()
    assert "maximi" not in names and "maximis" not in names and "toxic_variant" not in names
