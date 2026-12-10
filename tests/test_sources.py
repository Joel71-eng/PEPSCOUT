import json

import pytest

from pepscout import sources as src
from pepscout.config import load_config
from pepscout.dataprep import clean_raw

CARD_107 = {"data": {"id": 107, "sequence": "ALWKTLLKKVLKAAAK", "complexity": {"name": "Monomer"},
                     "targetActivities": [
    {"targetSpecies": {"name": "Klebsiella pneumoniae"}, "activityMeasureValue": "MIC",
     "concentration": "8", "unit": {"name": "µg/ml"}, "medium": {"name": "MHB"}},
    {"targetSpecies": {"name": "Klebsiella pneumoniae"}, "activityMeasureValue": "MBC",
     "concentration": "16", "unit": {"name": "µg/ml"}},
    {"targetSpecies": {"name": "Escherichia coli"}, "activityMeasureValue": "MIC",
     "concentration": "4", "unit": {"name": "µM"}},
    {"targetSpecies": {"name": "Klebsiella pneumoniae"}, "activityMeasureValue": "MIC",
     "concentration": ">64", "unit": {"name": "µM"}},
]}}
CARD_2 = {"data": {"id": 2, "sequence": "KKLLKKLLKKLL", "targetActivities": []}}


def fake_fetch(url):
    if "targetSpecies.value" in url:
        off = int(url.split("offset=")[1].split("&")[0])
        items = [{"id": 107, "name": "a"}, {"id": 2, "name": "b"}][off:off + 1]
        return json.dumps({"data": items, "totalCount": 2}).encode()
    return json.dumps(CARD_107 if url.endswith("/107") else CARD_2).encode()


def test_card_parsing_filters_species_and_measure():
    acts = src.activities_from_card(CARD_107, ["klebsiella pneumoniae"])
    assert [(a["mic_value"], a["unit"]) for a in acts] == [("8", "ug/ml"), (">64", "uM")]
    assert acts[0]["assay_medium"] == "MHB"


def test_fetch_dbaasp_paginates_and_feeds_dataprep(tmp_path):
    res = src.fetch_dbaasp("Klebsiella pneumoniae", max_peptides=5, fetch=fake_fetch, delay_s=0, page_size=1)
    assert res.n_peptides == 2 and res.n_cards_without_match == 1 and res.total_available == 2
    assert len(res.rows) == 2 and res.rows[0]["reference"] == "DBAASP:107"
    raw = tmp_path / "raw.csv"
    assert src.write_raw_csv(res.rows, raw, 5, 50) == 2
    report = clean_raw(raw, load_config("klebsiella"), tmp_path / "out")
    assert report["clean_rows"] == 1 and report["source_dbs"] == ["DBAASP"]  # exact value beats the ">64" for the same peptide+organism


def test_empty_search_is_a_clear_error():
    with pytest.raises(src.SourceError, match="no peptides"):
        src.fetch_dbaasp("Nothingus", fetch=lambda u: b'{"data": [], "totalCount": 0}')


def test_apd_checks_it_got_fasta():
    text, prov = src.fetch_apd("Plant AMPs (268)", fetch=lambda u: b">AP1 x\nGIGKF\n")
    assert text.startswith(">") and prov["source_db"] == "APD"
    with pytest.raises(src.SourceError, match="FASTA"):
        src.fetch_apd("Plant AMPs (268)", fetch=lambda u: b"<html>")
    with pytest.raises(src.SourceError):
        src.fetch_apd("nope")


def test_network_failure_message_mentions_upload():
    def boom(url):
        raise src.SourceError("could not reach example (x). Use Upload.")
    with pytest.raises(src.SourceError, match="Upload"):
        src.fetch_apd("Plant AMPs (268)", fetch=boom)


def test_diagnose_reports_keys():
    d = src.diagnose_dbaasp(fetch=fake_fetch)
    assert d["parsed_mic_records"] == 2 and "targetActivities" in d["card_keys"] and "targetSpecies" in d["activity_keys"]


def test_manual_filter_description_mentions_cutoff_and_organism():
    rows = dict(src.ManualFilters(panel_window_only=True).describe(load_config("klebsiella")))
    assert "klebsiella" in rows["Target organism"] and "16" in rows["Active means"] and "Panel window" in rows
