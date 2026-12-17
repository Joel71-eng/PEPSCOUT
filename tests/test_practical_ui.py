import json
import time

import pytest

from pepscout import sources, webflow
from pepscout.reportgen import render_report
from pepscout import api


def _fake_dbaasp(n_total, fail_after=None):
    """Fetcher with n_total peptides; every card request after ``fail_after`` raises SourceError."""
    calls = {"cards": 0}

    def fetch(url, *a, **k):
        if "/peptides/" in url:
            calls["cards"] += 1
            if fail_after is not None and calls["cards"] > fail_after:
                raise sources.SourceError("connection lost")
            pid = int(url.rsplit("/", 1)[1])
            return json.dumps({"id": pid, "sequence": "KLLKKLLKKLLKK",
                               "targetActivities": [{"targetSpecies": {"name": "Klebsiella pneumoniae"},
                                                     "activityMeasureValue": "8", "unit": {"name": "µM"}, "activityMeasureGroup": {"name": "MIC"}}]})
        off = int(url.split("offset=")[1].split("&")[0]) if "offset=" in url else 0
        lim = int(url.split("limit=")[1].split("&")[0]) if "limit=" in url else 50
        ids = list(range(off, min(n_total, off + lim)))
        return json.dumps({"totalCount": n_total, "data": [{"id": i} for i in ids]})
    return fetch, calls


def test_all_available_is_not_capped_at_400():
    fetch, calls = _fake_dbaasp(520)
    res = sources.fetch_dbaasp("Klebsiella pneumoniae", None, fetch=fetch, delay_s=0)
    assert res.n_peptides == 520 and calls["cards"] == 520


def test_user_chosen_number_is_respected():
    fetch, _ = _fake_dbaasp(300)
    assert sources.fetch_dbaasp("Klebsiella pneumoniae", 37, fetch=fetch, delay_s=0).n_peptides == 37


def test_connection_loss_keeps_partial_results():
    fetch, _ = _fake_dbaasp(100, fail_after=20)
    res = sources.fetch_dbaasp("Klebsiella pneumoniae", None, fetch=fetch, delay_s=0)
    assert res.n_peptides == 20 and any("already read were kept" in n for n in res.notes)


def test_download_panel_shows_percent_words_and_unknown_length_spinner():
    html = webflow.download_panel_html("Downloading from DBAASP", "DBAASP peptide 5 of 10", 0.5, 12.0)
    assert "50%" in html and "DBAASP peptide 5 of 10" in html and "Downloading from DBAASP" in html and "left" in html
    unknown = webflow.download_panel_html("Downloading from APD", "Working", None, 1.0)
    assert "ps-ring-spin" in unknown


def test_load_stream_yields_panels_then_result_and_cancels():
    def slow(prog):
        for i in range(8):
            prog(i / 8, desc=f"step {i}")
            time.sleep(0.15)
        return "result"
    kinds = [k for k, _ in webflow.load_stream("t", slow)]
    assert kinds[0] == "panel" and kinds[-1] == "done"
    seen = {}

    def forever(prog):
        while True:
            seen["n"] = seen.get("n", 0) + 1
            prog(0.1, desc="x")
            time.sleep(0.05)
    gen = webflow.load_stream("t", forever)
    next(gen)
    gen.close()                       # what Gradio does on Cancel
    time.sleep(0.3)
    n = seen["n"]
    time.sleep(0.3)
    assert seen["n"] == n             # the worker stopped


def test_load_stream_reraises_worker_errors():
    def boom(prog):
        raise ValueError("bad file")
    with pytest.raises(ValueError):
        list(webflow.load_stream("t", boom))


def test_figure_cards_and_report_figures_are_expandable():
    assert 'data-act="expand"' in webflow.figure_card("<svg></svg>") and 'data-act="save"' in webflow.figure_card("<svg></svg>")
    html = render_report(api.screen_text("GIGKFLHSAKKFGKAFVGEIMNS\nKWKLFKKIEKVGQNIRDGIIKAGPAVAVVGQATQIAK", "klebsiella"))
    assert 'class="figbtn"' in html and "lb" in html


def test_sample_size_accepts_any_number_up_to_the_ceiling():
    sess, _ = webflow.load_upload(webflow.demo_dataset_path(), "klebsiella")
    new, _ = webflow.select_samples(sess, "klebsiella", 250, "First n peptides in the file")
    assert new.n_peptides == 250
    new, _ = webflow.select_samples(sess, "klebsiella", None, "First n peptides in the file")
    assert new.n_peptides == sess.n_peptides
