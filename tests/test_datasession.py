import json

from pepscout import webflow

FASTA = ">AP1 test\nGIGKFLHSAKKFGKAFVGEIMNS\n>AP2\nKWKLFKKIEKVGQNIRDGIIKAGPAVAVVGQATQIAK\n>AP3\nFLPLIGRVLSGIL\n"


def test_apd_to_inspect_to_select_to_screen():
    sess, msg = webflow.load_apd("Plant AMPs (268)", "klebsiella", fetch=lambda u: FASTA.encode())
    assert sess.n_peptides == 3 and "known activity only" in msg and sess.context["citation"]
    html, figs, preview = webflow.inspect_session(sess, "klebsiella")
    assert "valid peptides" in html and len(preview) == 3 and set(figs) == {"length", "charge", "space"}
    sel, m = webflow.select_samples(sess, "klebsiella", 2, "Random sample (fixed seed)")
    assert sel.n_peptides == 2 and "Selected" in m
    out = webflow.screen_flow(sel.screen_path, "", "klebsiella")
    assert out.result is not None and len(out.result.rows) == 2


def test_download_failure_is_friendly():
    from pepscout import sources

    def boom(u):
        raise sources.SourceError("could not reach aps.unmc.edu (offline). Use Upload.")
    sess, msg = webflow.load_apd("Plant AMPs (268)", "klebsiella", fetch=boom)
    assert sess.screen_path is None and "Upload" in msg


def test_dbaasp_to_labelled_session():
    card = {"data": {"id": 7, "sequence": "ALWKTLLKKVLKAAAK", "targetActivities": [
        {"targetSpecies": {"name": "Klebsiella pneumoniae"}, "activityMeasureValue": "MIC", "concentration": "4",
         "unit": {"name": "µM"}}]}}

    def fetch(url):
        if "targetSpecies.value" in url:
            return json.dumps({"data": [{"id": 7}], "totalCount": 1}).encode()
        return json.dumps(card).encode()
    sess, msg = webflow.load_dbaasp("Klebsiella pneumoniae", 5, "klebsiella", 5, 50, fetch=fetch)
    assert sess.n_peptides == 1 and sess.labelled[0][2] == 1 and "DBAASP" in sess.label
    assert sess.context["filters"] and sess.clean_csv


def test_upload_labelled(tmp_path):
    p = tmp_path / "l.csv"
    p.write_text("id,sequence,active\na,KKLLKKLLKKLL,1\nb,GGSSGGSSGG,0\n", encoding="utf-8")
    sess, msg = webflow.load_upload(str(p), "klebsiella")
    assert len(sess.labelled) == 2 and sess.screen_path
    sess2, msg2 = webflow.load_upload(None, "klebsiella")
    assert sess2.screen_path is None
