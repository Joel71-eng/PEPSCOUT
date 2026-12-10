import re

from pepscout import reportgen
from pepscout.api import screen_text
from pepscout.example import run_example

TEXT = (">pos\nGIGKFLHSAKKFGKAFVGEIMNS\nrole\n")


def _result(tmp_path):
    return run_example(tmp_path)


def test_report_is_self_contained_and_has_all_sections(tmp_path):
    html = reportgen.render_report(_result(tmp_path), {"source": "test"}, generated="2026-01-01")
    assert not re.search(r'(src|href)="https?://', html)           # no external requests
    for sec in ("summary", "data", "ranking", "plots", "candidates", "tools", "limits"):
        assert f'id="{sec}"' in html and f'href="#{sec}"' in html
    assert "Predicted, not measured" in html and "What it means" in html and "generated 2026-01-01" in html


def test_headline_candidate_is_never_a_control(tmp_path):
    r = _result(tmp_path)
    html = reportgen.render_report(r)
    best = re.search(r"shortlisted candidate is <b>([^<]+)</b>", html).group(1)
    row = next(x for x in r.rows if x["id"] == best)
    assert row["shortlist"] and row["role"] != "negative_control"


def test_scrambled_controls_ranking_high_triggers_warning(tmp_path):
    html = reportgen.render_report(_result(tmp_path))
    assert "scrambled sequences rank in the upper half" in html


def test_user_text_is_escaped():
    r = screen_text(">a<script>alert(1)</script>\nGIGKFLHSAKKFGKAFVGEIMNS")
    html = reportgen.render_report(r, {"source": "<b>x</b>"})
    assert "<script>alert" not in html and "&lt;b&gt;x&lt;/b&gt;" in html


def test_report_is_deterministic(tmp_path):
    a = reportgen.render_report(_result(__import__("pathlib").Path(__import__("tempfile").mkdtemp())))
    b = reportgen.render_report(_result(__import__("pathlib").Path(__import__("tempfile").mkdtemp())))
    assert a == b
