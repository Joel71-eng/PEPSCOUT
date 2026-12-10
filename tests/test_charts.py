import xml.dom.minidom as minidom

from pepscout import charts
from pepscout.api import screen_text

TEXT = ">a\nGIGKFLHSAKKFGKAFVGEIMNS\n>b\nKWKLFKKIEKVGQNIRDGIIKAGPAVAVVGQATQIAK\n>c\nFLPLIGRVLSGIL"


def _wellformed(svg):
    minidom.parseString(svg)  # raises on malformed XML
    assert svg.startswith("<svg") and "<title>" in svg or "No data" in svg


def test_all_figures_are_wellformed_svg():
    r = screen_text(TEXT)
    for svg in charts.result_figures(r.rows, r.weights_used).values():
        _wellformed(svg)
    for svg in charts.peptide_figures(r.rows[0]).values():
        minidom.parseString(svg)


def test_ids_are_escaped():
    row = {"id": "<script>x</script>", "sequence": "KKLL", "liability_map": "....", "weighted_score": 0.5,
           **{f"obj_{o}": 0.5 for o in charts.OBJECTIVES}}
    svg = charts.score_breakdown_svg([row], {o: 1 for o in charts.OBJECTIVES})
    assert "<script>" not in svg
    minidom.parseString(svg)


def test_empty_inputs_do_not_crash():
    for svg in (charts.score_breakdown_svg([], {}), charts.property_scatter_svg([]),
                charts.histogram_svg([], "t", "x"), charts.bar_counts_svg({}, "t"),
                charts.helical_wheel_svg(""), charts.liability_strip_svg("", "")):
        minidom.parseString(svg)


def test_scatter_thins_but_keeps_shortlist():
    rows = [{"id": str(i), "charge": i % 7, "hydrophobic_fraction": (i % 5) / 5, "shortlist": i == 3} for i in range(20000)]
    svg = charts.property_scatter_svg(rows, max_points=500)
    assert svg.count("<circle") < 1000 and "3: " in svg
