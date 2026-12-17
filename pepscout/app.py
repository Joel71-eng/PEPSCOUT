"""PepScout web app (Gradio): sidebar navigation, database download or upload, inspect, animated screening,
interactive results, safety-constrained suggester and the HTML report builder.

Install with ``pip install "pepscout[app]"`` and run ``pepscout app`` or ``python app.py``.
Privacy: only peptide sequences are accepted and PepScout stores nothing beyond the temporary files of a run.
All logic lives in ``webflow.py`` (tested without a browser); this file only wires it to the page.
"""
from __future__ import annotations

import base64
import html as _html
import tempfile
from datetime import date
from pathlib import Path

from . import crosscheck, reportgen, sources, theme, webflow
from .config import available_panels, load_config
from .messages import DISCLAIMER, PANEL_NAMES, predicted_by

PLACEHOLDER = "GIGKFLHSAKKFGKAFVGEIMNS\nmy_peptide,KWKLFKKIEKVGQNIRDGIIKAGPAVAVVGQATQIAK"
SOURCE_CHOICES = ["Download from DBAASP (with MIC values)", "Download from APD (sequence lists)",
                  "Upload my own file", "Try the SYNTHETIC demo set"]
SAMPLE_MODES = ["First N peptides", "Random sample (fixed seed)", "Only inside the panel's property window"]
SECTION_KEYS = [k for k, _, _ in theme.NAV]


def _logo_html() -> str:
    try:
        from .logo_data import LOGO_B64, LOGO_EXT
        mime = "image/png" if LOGO_EXT.lower().endswith("png") else "image/jpeg"
        return f'<img src="data:{mime};base64,{LOGO_B64}" alt="PepScout logo" style="width:54px;height:54px;border-radius:14px;object-fit:cover">'
    except Exception:  # noqa: BLE001 - the logo is optional
        return theme.icon_svg("flask", 30, "#fff")


def _brand() -> str:
    return (f'<div class="ps-brand"><div class="ps-logo">{_logo_html()}</div><div><h1>PepScout</h1>'
            "<p>Deployment-aware antimicrobial peptide screening for Uganda. Predicted, never measured.</p></div>"
            '<span class="ps-pill">Open and reproducible</span></div>')


def _home() -> str:
    cards = [
        ("data", "1 &middot; Get data", "Download peptides from DBAASP or APD, or upload your own CSV, TSV or FASTA."),
        ("inspect", "2 &middot; Inspect", "See lengths, charges and property space. Choose which peptides to screen."),
        ("screen", "3 &middot; Screen", "Watch the pipeline score gut survival, producibility, fate and detectability."),
        ("results", "4 &middot; Explore", "Ranked table, plots, and a card for each candidate with a helical wheel."),
        ("suggest", "5 &middot; Suggest", "Learn from labelled data and propose guarded variants of known actives."),
        ("report", "6 &middot; Report", "One offline HTML report with plots, readings and the full ranking."),
    ]
    html = "".join(f'<div class="ps-step-card"><span class="ps-chip">{theme.icon_svg(i, 26)}</span><h3>{t}</h3><p>{d}</p></div>'
                   for i, t, d in cards)
    return (theme.section_header("home", "Welcome", "From a list of peptides to a ranked, explained shortlist in six steps.")
            + f'<div class="ps-hero">{html}</div>'
            + '<div class="ps-rule"><b>Golden rule: a prediction is a hypothesis, never a result.</b> '
              "No mode here raises toxicity or haemolysis, every output says predicted, and nothing you load is stored.</div>")


def _about() -> str:
    rows = "".join(f"<tr><td><b>{_html.escape(t['tool'])}</b></td><td>{_html.escape(t['role'])}</td>"
                   f"<td>{_html.escape(t.get('version', '-'))}</td><td>{_html.escape(t['status'])}</td>"
                   f"<td>{_html.escape(t['detail'])}</td></tr>" for t in crosscheck.tool_status())
    src = "".join(f"<li><b>{_html.escape(s.title)}</b>: {_html.escape(s.provides)} <i>{_html.escape(s.terms_note)}</i> "
                  f"Cite: {_html.escape(s.citation)}</li>" for s in sources.SOURCES.values())
    return (theme.section_header("about", "About, tools and limits", "What is integrated, what is not, and why.")
            + f'<div class="ps-banner ps-warn"><b>Predicted, not measured.</b> {_html.escape(DISCLAIMER)}</div>'
            + "<h3>Tools</h3><div style='overflow-x:auto'><table class='ps-table'><tr><th>Tool</th><th>Role</th><th>Version</th>"
              f"<th>Status</th><th>Detail</th></tr>{rows}</table></div>"
            + f"<h3>Data sources</h3><ul>{src}</ul>"
            + "<h3>Software and hosting</h3><p>PepScout is open source (MIT licence). The interface is built with Gradio (Apache 2.0). "
              "This copy is hosted on Hugging Face Spaces (free hosting). Nothing you enter is stored.</p>"
            + "<h3>Limits you should know</h3><ul><li>Published activity predictors lean towards E. coli; check Klebsiella on held-out "
              "data with the benchmark.</li><li>With only the charge baseline, scrambled controls can outrank real peptides: the "
              "report warns when that happens.</li><li>Scientific thresholds are proposals until the science lead confirms them.</li>"
              "<li>The suggester proposes edits of known actives with guard rails; it is not a design oracle and has no mode that "
              "raises toxicity or haemolysis.</li></ul>")


def build_interface():
    import gradio as gr  # optional dependency, imported lazily so the core stays light

    panels = available_panels()
    with gr.Blocks(title="PepScout") as demo:
        sess = gr.State(webflow.DataSession())
        outcome = gr.State(None)
        sug_text = gr.State("")
        gr.HTML(_brand())

        with gr.Row(elem_id="ps-shell"):
            # ------------------------------------------------------------ navigation
            with gr.Column(scale=0, elem_id="ps-nav"):
                nav_btns = {k: gr.Button(label, elem_id=f"nav-{k}", elem_classes=["ps-navbtn"],
                                         variant="primary" if k == "home" else "secondary")
                            for k, label, _ in theme.NAV}
                panel_labels = PANEL_NAMES
                panel = gr.Dropdown(choices=[(panel_labels.get(p, p), p) for p in panels],
                                    value="klebsiella" if "klebsiella" in panels else panels[0],
                                    label="Pathogen panel", info="Sets the target organism, filters and weights.")
                loaded_chip = gr.HTML('<div class="ps-idle">No data loaded yet.</div>')

            # ------------------------------------------------------------ sections
            with gr.Column(elem_id="ps-main"):
                secs = {}

                # HOME
                with gr.Column(visible=True) as secs["home"]:
                    gr.HTML(_home())
                    with gr.Row():
                        start_btn = gr.Button("Start: choose data", variant="primary", elem_classes=["ps-act"], elem_id="btn-start")
                        demo_btn0 = gr.Button("Try it now with the SYNTHETIC demo set", elem_classes=["ps-act"], elem_id="btn-demo-home")

                # DATA
                with gr.Column(visible=False) as secs["data"]:
                    gr.HTML(theme.section_header("data", "Get your data", "Download from a public database, or upload a file. "
                                                 "Nothing is stored; a download is fetched when you press the button."))
                    source = gr.Radio(SOURCE_CHOICES, value=SOURCE_CHOICES[0], label="Where does the data come from?")
                    with gr.Group(visible=True) as g_dbaasp:
                        gr.Markdown("**DBAASP** holds measured activities (MIC), so it can be cleaned, labelled, benchmarked and "
                                    "used by the suggester. The download makes one polite request per peptide, so expect roughly 1 minute per 150 "
                                    "peptides. If the connection drops, the peptides already read are kept.")
                        species = gr.Textbox(label="Target organism", value="Klebsiella pneumoniae")
                        with gr.Row():
                            max_n = gr.Number(value=500, minimum=10, maximum=200000, precision=0,
                                              label="How many peptides to fetch (type any number)")
                            all_n = gr.Checkbox(value=False, label="All available (slower)")
                        with gr.Row():
                            min_len = gr.Slider(2, 50, value=5, step=1, label="Shortest peptide")
                            max_len = gr.Slider(10, 100, value=50, step=1, label="Longest peptide")
                        with gr.Row():
                            dbaasp_go = gr.Button("Download from DBAASP", variant="primary", elem_classes=["ps-act"], elem_id="btn-download-dbaasp")
                            conn_btn = gr.Button("Test connection", elem_classes=["ps-act"], elem_id="btn-test-conn")
                    with gr.Group(visible=False) as g_apd:
                        gr.Markdown("**APD** lists contain peptides with known activity (sequences only): good for screening and ranking, "
                                    "but with no MIC values and no inactive peptides they cannot train or test a model.")
                        apd_cat = gr.Dropdown(list(sources.APD_FILES), value=list(sources.APD_FILES)[0], label="Which APD list?")
                        apd_go = gr.Button("Download from APD", variant="primary", elem_classes=["ps-act"], elem_id="btn-download-apd")
                    with gr.Group(visible=False) as g_upload:
                        gr.Markdown("**Upload** a CSV/TSV with a `sequence` column (optional `id`, `organism`, `active`), a raw MIC table "
                                    "(`sequence, organism, mic_value, unit`), or a FASTA file. Excel files: save as CSV first.")
                        up_file = gr.File(label="Choose a file", file_types=[".csv", ".tsv", ".txt", ".fasta", ".fa", ".faa"])
                        up_go = gr.Button("Load this file", variant="primary", elem_classes=["ps-act"], elem_id="btn-load-upload")
                    with gr.Group(visible=False) as g_demo:
                        gr.Markdown("A **SYNTHETIC** labelled set (invented rule, 10% label noise). It only exists to try the app: "
                                    "results say nothing about real peptides.")
                        demo_btn = gr.Button("Use the SYNTHETIC demo set", variant="primary", elem_classes=["ps-act"], elem_id="btn-demo")
                    cancel_btn = gr.Button("Cancel the download", size="sm")
                    data_status = gr.HTML()
                    with gr.Accordion("Selection rules applied (from the developer manual, section 9.2)", open=False):
                        rules_html = gr.HTML(_rules_html(panels[0]))

                # INSPECT
                with gr.Column(visible=False) as secs["inspect"]:
                    gr.HTML(theme.section_header("inspect", "Inspect and choose samples", "Look before you screen: what is in the "
                                                 "data, how it sits in property space, and how many peptides to take."))
                    insp_status = gr.HTML()
                    insp_charts = gr.HTML()
                    insp_table = gr.Dataframe(headers=["id", "sequence", "length", "charge", "hydrophobic fraction", "moment"],
                                              label="Preview (first 200 peptides)", interactive=False, wrap=True, max_height=320)
                    gr.Markdown("### Choose samples")
                    with gr.Row():
                        sel_n = gr.Number(value=2000, minimum=1, maximum=webflow.MAX_WEB_PEPTIDES, precision=0,
                                          label=f"How many peptides to screen (up to {webflow.MAX_WEB_PEPTIDES:,}; "
                                                "set PEPSCOUT_MAX_PEPTIDES to raise this on a bigger machine)")
                        sel_mode = gr.Radio(SAMPLE_MODES, value=SAMPLE_MODES[0], label="How to choose")
                    with gr.Row():
                        sel_controls = gr.Slider(0, 20, value=0, step=1, label="Positive controls from the data (held-out known actives; labelled data only)")
                        sel_btn = gr.Button("Apply selection", elem_classes=["ps-act"], elem_id="btn-sel")
                        to_screen = gr.Button("Continue to Screen", variant="primary", elem_classes=["ps-act"], elem_id="btn-to-screen")
                    sel_status = gr.HTML()
                    with gr.Accordion("Benchmark the data (needs a raw MIC table, so labels carry provenance)", open=False):
                        bench_btn = gr.Button("Run benchmark on held-out clusters", elem_classes=["ps-act"], elem_id="btn-bench")
                        bench_html = gr.HTML()
                        bench_figs = gr.HTML()

                # SCREEN
                with gr.Column(visible=False) as secs["screen"]:
                    gr.HTML(theme.section_header("screen", "Screen", "Run the pipeline on the loaded peptides, or on sequences you paste here."))
                    screen_chip = gr.HTML('<div class="ps-idle">Load data first, or paste sequences below.</div>')
                    paste = gr.Textbox(label="Or paste sequences instead (one per line, id,SEQUENCE, or FASTA)", lines=5, placeholder=PLACEHOLDER)
                    run_btn = gr.Button("Run screening", variant="primary", elem_classes=["ps-act"], elem_id="btn-run-screen")
                    tracker = gr.HTML('<div class="ps-idle">The animated progress appears here while screening runs.</div>')

                # RESULTS
                with gr.Column(visible=False) as secs["results"]:
                    gr.HTML(theme.section_header("results", "Results", "Ranked candidates, charts and a card for each peptide. Predicted, not measured."))
                    res_tiles = gr.HTML()
                    res_status = gr.HTML()
                    with gr.Tabs():
                        with gr.Tab("Table"):
                            res_table = gr.Dataframe(headers=webflow.TABLE_HEADERS, interactive=False, wrap=True, max_height=520,
                                                     label="Top 500 by rank (the CSV has every row)")
                        with gr.Tab("Charts"):
                            res_charts = gr.HTML()
                        with gr.Tab("Peptide"):
                            pick = gr.Dropdown(choices=[], label="Choose a peptide", filterable=True)
                            detail = gr.HTML(webflow.peptide_detail(None, None))
                    with gr.Row():
                        csv_file = gr.File(label="Download ranked CSV")
                        html_file = gr.File(label="Download quick HTML report")
                    to_report = gr.Button("Build the full report", variant="primary", elem_classes=["ps-act"], elem_id="btn-to-report")

                # SUGGEST
                with gr.Column(visible=False) as secs["suggest"]:
                    gr.HTML(theme.section_header("suggest", "Suggest sequences", "Learn from labelled data, then propose small, guarded edits of known actives."))
                    gr.HTML('<div class="ps-banner ps-info"><b>Guard rails.</b> Every suggestion keeps the haemolysis-risk proxy at or below its '
                            "parent's, passes the panel filters, adds no cysteine and is not already in your data. The model is first checked on "
                            "held-out clusters; if it cannot beat the charge baseline you are told so. Suggestions are hypotheses for a lab to test.</div>")
                    sug_chip = gr.HTML('<div class="ps-idle">Needs a labelled dataset (a DBAASP download, a raw MIC table, or a file with an <code>active</code> column).</div>')
                    sug_n = gr.Slider(5, 50, value=15, step=1, label="How many suggestions")
                    sug_btn = gr.Button("Suggest sequences", variant="primary", elem_classes=["ps-act"], elem_id="btn-run-suggest")
                    sug_status = gr.HTML()
                    sug_table = gr.Dataframe(headers=["Sequence", "Parent", "Edits", "P(active)", "Parent P", "Gain", "Haemolysis proxy", "Parent proxy", "Novelty"], interactive=False, wrap=True, max_height=420, label="Suggestions")
                    with gr.Row():
                        sug_file = gr.File(label="Download suggestions CSV")
                        sug_to_screen = gr.Button("Screen these suggestions", elem_classes=["ps-act"], elem_id="btn-sug-screen")

                # REPORT
                with gr.Column(visible=False) as secs["report"]:
                    gr.HTML(theme.section_header("report", "Report", "One offline HTML file: summary, methods, ranking, plots with plain-language "
                                                 "readings, candidate cards, tool checks and limits."))
                    rep_btn = gr.Button("Build the report", variant="primary", elem_classes=["ps-act"], elem_id="btn-build-report")
                    rep_status = gr.HTML()
                    rep_file = gr.File(label="Download the report (HTML, works offline)")
                    rep_view = gr.HTML()

                # ABOUT
                with gr.Column(visible=False) as secs["about"]:
                    gr.HTML(_about())

        # ================================================================ wiring
        nav_outputs = [secs[k] for k in SECTION_KEYS] + [nav_btns[k] for k in SECTION_KEYS]

        def nav(key):
            return ([gr.update(visible=(k == key)) for k in SECTION_KEYS]
                    + [gr.update(variant="primary" if k == key else "secondary") for k in SECTION_KEYS])

        def skip_nav():
            return [gr.skip() for _ in nav_outputs]

        for key, btn in nav_btns.items():
            btn.click(lambda key=key: nav(key), outputs=nav_outputs, show_progress="hidden")
        start_btn.click(lambda: nav("data"), outputs=nav_outputs, show_progress="hidden")

        # --- data source selection
        def show_source(choice):
            return (gr.update(visible=choice == SOURCE_CHOICES[0]), gr.update(visible=choice == SOURCE_CHOICES[1]),
                    gr.update(visible=choice == SOURCE_CHOICES[2]), gr.update(visible=choice == SOURCE_CHOICES[3]))
        source.change(show_source, source, [g_dbaasp, g_apd, g_upload, g_demo], show_progress="hidden")

        def on_panel(p):
            cfg = load_config(p)
            org = (cfg["organism_match"] or ["Klebsiella pneumoniae"])[0].title()
            return org, _rules_html(p)
        panel.change(on_panel, panel, [species, rules_html], show_progress="hidden")

        def chip(s):
            if not s or not s.screen_path:
                return '<div class="ps-idle">No data loaded yet.</div>'
            lab = f" &middot; {len(s.labelled):,} labelled" if s.labelled else ""
            return (f'<div class="ps-banner ps-ok"><b>Loaded:</b> {_html.escape(s.label or "data")}<br>{s.n_peptides:,} peptides{lab}</div>')

        # Each loader returns: session, status, loaded chip
        def _stream(title, work):
            """Run a loader in a thread and stream the big animated panel; the last yield is the real result."""
            try:
                for kind, payload in webflow.load_stream(title, work):
                    if kind == "panel":
                        yield gr.skip(), payload, gr.skip()
                    else:
                        s, msg = payload
                        yield s, msg, chip(s)
            except Exception as exc:   # noqa: BLE001 - shown to the user
                yield gr.skip(), webflow.banner("error", _html.escape(f"{title} failed: {exc}")), gr.skip()

        def do_dbaasp(sp, n, all_flag, lo, hi, pn):
            limit = None if all_flag else n
            yield from _stream("Downloading from DBAASP",
                               lambda p: webflow.load_dbaasp(sp, limit, pn, lo, hi, progress=p))

        def do_apd(cat, pn):
            yield from _stream("Downloading from APD", lambda p: webflow.load_apd(cat, pn, progress=p))

        def do_upload(f, pn):
            yield from _stream("Reading your file", lambda p: webflow.load_upload(f, pn, p))

        def do_demo(pn):
            def work(p):
                s, msg = webflow.load_upload(webflow.demo_dataset_path(), pn, p)
                s.context["source"] = "SYNTHETIC demo set generated by PepScout (not real data)"
                s.label = "SYNTHETIC demo set"
                return s, msg
            yield from _stream("Preparing the SYNTHETIC demo set", work)

        def inspect_all(s, pn):
            tl, figs, preview = webflow.inspect_session(s, pn)
            grid = "".join(webflow.figure_card(v) for v in figs.values())
            return tl, (f'<div class="ps-grid">{grid}</div>' if grid else ""), preview

        def chips_for(s):
            ok = s and s.screen_path
            sc = (f'<div class="ps-banner ps-info">Will screen <b>{s.n_peptides:,}</b> peptides from {_html.escape(s.label or "your data")}.</div>'
                  if ok else '<div class="ps-idle">Load data first, or paste sequences below.</div>')
            sg = (f'<div class="ps-banner ps-ok">Learning from <b>{len(s.labelled):,}</b> labelled peptides in {_html.escape(s.label)}.</div>'
                  if s and s.labelled else
                  '<div class="ps-banner ps-warn">The loaded data has no labels. Use a DBAASP download, a raw MIC table, '
                  'or a file with an <code>active</code> column.</div>')
            return sc, sg

        def go_if_loaded(s):
            return nav("inspect") if s and s.screen_path else skip_nav()

        load_outputs = [sess, data_status, loaded_chip]
        post = dict(fn=inspect_all, inputs=[sess, panel], outputs=[insp_status, insp_charts, insp_table], show_progress="hidden")
        load_events = []
        for trigger, fn, ins in ((dbaasp_go.click, do_dbaasp, [species, max_n, all_n, min_len, max_len, panel]),
                                 (apd_go.click, do_apd, [apd_cat, panel]),
                                 (up_go.click, do_upload, [up_file, panel]),
                                 (demo_btn.click, do_demo, [panel]),
                                 (demo_btn0.click, do_demo, [panel])):
            ev = trigger(fn, ins, load_outputs, show_progress="hidden")
            load_events.append(ev)
            (ev.then(**post)
             .then(chips_for, sess, [screen_chip, sug_chip], show_progress="hidden")
             .then(go_if_loaded, sess, nav_outputs, show_progress="hidden"))

        cancel_btn.click(lambda: webflow.banner("info", "Cancelled. Nothing was loaded; press a download button to start again."),
                         None, data_status, cancels=load_events, show_progress="hidden")

        def test_conn(sp):
            try:
                d = sources.diagnose_dbaasp(sp)
                body = "<br>".join(f"<b>{_html.escape(str(k))}</b>: {_html.escape(str(v))}" for k, v in d.items())
                ok = d.get("parsed_mic_records", 0) > 0
                return webflow.banner("ok" if ok else "warn",
                                      ("DBAASP answered and MIC records were parsed." if ok else
                                       "DBAASP answered but no MIC records could be parsed. Send this output to the developer.")
                                      + "<br>" + body)
            except Exception as exc:  # noqa: BLE001
                return webflow.banner("error", _html.escape(str(exc)) + "<br>If this keeps failing, download the file from the website and use Upload.")
        conn_btn.click(test_conn, species, data_status, show_progress="minimal")

        # --- inspect
        def apply_sel(s, pn, n, mode, nc):
            new, msg = webflow.select_samples(s, pn, n, mode, n_controls=nc)
            return new, msg, chip(new)
        sel_btn.click(apply_sel, [sess, panel, sel_n, sel_mode, sel_controls], [sess, sel_status, loaded_chip]).then(
            chips_for, sess, [screen_chip, sug_chip], show_progress="hidden")
        to_screen.click(lambda: nav("screen"), outputs=nav_outputs, show_progress="hidden")

        def do_bench(s, pn):
            msg, figs = webflow.benchmark_flow(getattr(s, "clean_csv", None), getattr(s, "labels_csv", None), pn)
            return msg, "".join(f'<div class="ps-fig">{v}</div>' for v in figs.values())
        bench_btn.click(do_bench, [sess, panel], [bench_html, bench_figs], show_progress="full")

        # --- screen (animated)
        def run_screen_ui(s, text, pn):
            import time
            t0 = time.time()
            path = None if (text or "").strip() else (s.screen_path if s else None)
            for kind, payload in webflow.screen_stream(path, text or "", pn):
                if kind == "tracker":
                    yield (payload, gr.skip(), gr.skip(), gr.skip(), gr.skip(), gr.skip(), gr.skip(), gr.skip(), gr.skip(), gr.skip())
                else:
                    out = payload
                    done = webflow.tracker_html("done", 1, 1, time.time() - t0) if out.result is not None else \
                        '<div class="ps-idle">Screening did not run.</div>'
                    grid = "".join(webflow.figure_card(v) for v in out.figures.values())
                    yield (done, out, out.tiles_html, out.status_html, out.table,
                           f'<div class="ps-grid">{grid}</div>' if grid else "",
                           gr.update(choices=out.peptide_ids, value=out.peptide_ids[0] if out.peptide_ids else None),
                           out.csv_path, out.html_path, webflow.peptide_detail(out.result, out.peptide_ids[0] if out.peptide_ids else None))
        screen_outputs = [tracker, outcome, res_tiles, res_status, res_table, res_charts, pick, csv_file, html_file, detail]

        def go_if_screened(o):
            return nav("results") if o is not None and o.result is not None else skip_nav()

        run_btn.click(run_screen_ui, [sess, paste, panel], screen_outputs, show_progress="hidden").then(
            go_if_screened, outcome, nav_outputs, show_progress="hidden")
        pick.change(lambda o, pid: webflow.peptide_detail(o.result if o else None, pid), [outcome, pick], detail, show_progress="hidden")

        # --- suggest
        def do_suggest(s, pn, n, progress=gr.Progress()):
            r = webflow.suggest_flow(s.labelled if s else [], pn, n, progress)
            return r.status_html, r.table, r.csv_path, r.text
        sug_btn.click(do_suggest, [sess, panel, sug_n], [sug_status, sug_table, sug_file, sug_text], show_progress="full")

        def send_to_screen(txt):
            if not txt:
                return gr.skip(), *skip_nav()
            return (txt, *nav("screen"))
        sug_to_screen.click(send_to_screen, sug_text, [paste] + nav_outputs, show_progress="hidden")

        # --- report
        def build_report(o, s):
            if o is None or o.result is None:
                return webflow.banner("info", "Screen some peptides first; the report is built from the results."), None, ""
            ctx = dict(s.context) if s else {}
            doc = reportgen.render_report(o.result, ctx, generated=date.today().isoformat())
            path = Path(tempfile.mkdtemp(prefix="pepscout_")) / "pepscout_report.html"
            path.write_text(doc, encoding="utf-8", newline="\n")
            frame = (f'<iframe title="PepScout report preview" style="width:100%;height:760px;border:1px solid var(--border-color-primary);'
                     f'border-radius:14px;background:#fff" srcdoc="{_html.escape(doc, quote=True)}"></iframe>')
            return webflow.banner("ok", "Report built. Preview below; download the file to keep or share it (it works offline)."), str(path), frame
        rep_btn.click(build_report, [outcome, sess], [rep_status, rep_file, rep_view], show_progress="full")
        to_report.click(lambda: nav("report"), outputs=nav_outputs, show_progress="hidden").then(
            build_report, [outcome, sess], [rep_status, rep_file, rep_view], show_progress="full")

    demo.queue(max_size=20)
    return demo


def _rules_html(panel_name: str) -> str:
    try:
        cfg = load_config(panel_name)
        rows = sources.ManualFilters().describe(cfg)
    except Exception:  # noqa: BLE001
        return ""
    return ("<table class='ps-table'>" + "".join(f"<tr><td><b>{_html.escape(k)}</b></td><td>{_html.escape(v)}</td></tr>" for k, v in rows)
            + "</table>")


def launch_kwargs() -> dict:
    """Theme and CSS are launch-time arguments in Gradio 6."""
    # No Gradio/API/Settings footer: the About page credits Gradio and the host. pwa=True keeps the app installable.
    return {"theme": theme.make_theme(), "css": theme.css(), "js": theme.FIG_JS, "footer_links": [], "pwa": True}


def launch(host: str = "127.0.0.1", port: int = 7860, share: bool = False) -> None:
    try:
        demo = build_interface()
    except ImportError as exc:
        raise SystemExit("The web app needs Gradio: pip install 'pepscout[app]'") from exc
    demo.launch(server_name=host, server_port=port, share=share, **launch_kwargs())
