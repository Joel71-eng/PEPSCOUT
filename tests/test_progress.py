from pepscout import webflow
from pepscout.api import screen_text

TEXT = ">a\nGIGKFLHSAKKFGKAFVGEIMNS\n>b\nKWKLFKKIEKVGQNIRDGIIKAGPAVAVVGQATQIAK"


def test_stage_callbacks_in_order_and_results_unchanged():
    seen = []
    a = screen_text(TEXT)
    from pepscout import api
    from pepscout.config import load_config
    from pepscout.seqio import parse_text
    cfg = load_config("klebsiella")
    b = api.screen_parsed(parse_text(TEXT, max_length=cfg["max_input_length"]), cfg, "x",
                          on_stage=lambda n, d, t: seen.append(n))
    order = [s for i, s in enumerate(seen) if i == 0 or s != seen[i - 1]]
    assert order[:4] == ["predict", "profile", "rank", "cluster"] and order[-1] == "finish"
    assert [r["id"] for r in a.rows] == [r["id"] for r in b.rows]


def test_stream_ends_with_outcome(tmp_path):
    events = list(webflow.screen_stream(None, TEXT, "klebsiella"))
    assert events[-1][0] == "done" and events[-1][1].result is not None
    assert all(k == "tracker" for k, _ in events[:-1])


def test_tracker_marks_done_and_current():
    html = webflow.tracker_html("rank", 0, 1, 3.2)
    assert html.count("ps-done") == 3 and html.count("ps-now") == 1 and "3s elapsed" in html
