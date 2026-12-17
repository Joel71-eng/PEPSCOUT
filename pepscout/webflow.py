"""The logic behind the web app, with no Gradio import so it can be tested directly.

Every function returns plain data or HTML strings. User-supplied text (ids, file
names, error messages) is always HTML-escaped before it reaches a page.
"""
from __future__ import annotations

import math
import tempfile
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from . import api, charts, datasets, reportgen
from .benchmark import BenchmarkError, load_dataset, run_benchmark
from .config import Config, load_config
from .dataprep import DataPrepError, clean_raw
from .messages import DISCLAIMER, predicted_by
from .config import sha256_file
from .provenance import sha256_text
from .report import write_csv
from .seqio import ParseResult, parse_text
from .suggest import SuggestResult, check_model, suggest

MAX_WEB_PEPTIDES = int(__import__("os").environ.get("PEPSCOUT_MAX_PEPTIDES", "50000"))   # memory ceiling of the web app; raise it on a bigger machine
TOP_ROWS_SHOWN = 500
TABLE_COLUMNS = ["rank", "id", "sequence", "length", "charge", "weighted_score", "passes_filters", "pareto", "shortlist"]
TABLE_HEADERS = ["Rank", "Peptide", "Sequence", "Length", "Charge", "Score", "Filters", "Pareto", "Shortlist"]
SUGGEST_COLUMNS = ["sequence", "parent_id", "mutations", "p_active", "parent_p_active", "gain",
                   "haemolysis_proxy", "parent_haemolysis_proxy", "novelty"]


# ---------------------------------------------------------------- small HTML helpers
def banner(kind: str, html: str) -> str:
    """kind: info | warn | error | ok. ``html`` must already be safe."""
    return f'<div class="ps-banner ps-{kind}">{html}</div>'


def tiles(items: Sequence[Tuple[str, str, str]]) -> str:
    cells = "".join(
        f'<div class="ps-tile"><div class="ps-num">{escape(str(v))}</div><div class="ps-lab">{escape(l)}</div>'
        f'<div class="ps-hint">{escape(h)}</div></div>' for v, l, h in items)
    return f'<div class="ps-tiles">{cells}</div>'


def _bullets(items: Sequence[str], limit: int = 8) -> str:
    shown = "".join(f"<li>{escape(str(i))}</li>" for i in items[:limit])
    more = f"<li>... and {len(items) - limit} more</li>" if len(items) > limit else ""
    return f"<ul>{shown}{more}</ul>" if items else ""


def figure_card(svg: str, caption: str = "") -> str:
    cap = f'<div class="ps-cap">{escape(caption)}</div>' if caption else ""
    # the buttons are wired by the global script in pepscout/theme.py (JS, event delegation)
    tools = ('<div class="ps-figtools"><button type="button" class="ps-fbtn" data-act="expand" title="Open full screen">Expand</button>'
             '<button type="button" class="ps-fbtn" data-act="save" title="Save this chart as an SVG file">Save SVG</button></div>')
    return f'<div class="ps-fig">{tools}{svg}{cap}</div>'


# ---------------------------------------------------------------- screening
@dataclass
class ScreenOutcome:
    status_html: str = ""
    tiles_html: str = ""
    figures: Dict[str, str] = field(default_factory=dict)
    table: List[list] = field(default_factory=list)
    peptide_ids: List[str] = field(default_factory=list)
    result: object = None
    csv_path: Optional[str] = None
    html_path: Optional[str] = None


def _fmt_cell(v):
    if v is True:
        return "yes"
    if v is False:
        return "no"
    if isinstance(v, float) and math.isnan(v):
        return None
    return v


def _tmpdir() -> Path:
    return Path(tempfile.mkdtemp(prefix="pepscout_"))


def _parse_input(file_path: Optional[str], text: str, cfg: Config) -> Tuple[ParseResult, str, List[str]]:
    notes: List[str] = []
    if file_path:
        parsed = datasets.peptides_from_table(file_path, max_length=cfg["max_input_length"])
        digest = sha256_file(file_path)
        notes.append(f"read {Path(file_path).name}")
    else:
        parsed = parse_text(text, max_length=cfg["max_input_length"])
        digest = sha256_text(text)
    if len(parsed.records) > MAX_WEB_PEPTIDES:
        notes.append(f"{len(parsed.records):,} peptides found; this web app screens the first {MAX_WEB_PEPTIDES:,}. "
                     "Run PepScout locally (pepscout screen) for more.")
        parsed.records = parsed.records[:MAX_WEB_PEPTIDES]
    return parsed, digest, notes


def screen_flow(file_path: Optional[str], text: str, panel: str, progress=None, on_stage=None) -> ScreenOutcome:
    """Screen an uploaded file (preferred) or pasted text. Never raises for bad input."""
    out = ScreenOutcome()
    stage = on_stage or (lambda name, done, total: None)
    if not file_path and not (text or "").strip():
        out.status_html = banner("info", "Upload a file or paste at least one peptide sequence, then press <b>Screen</b>.")
        return out
    try:
        cfg = load_config(panel)
        if progress:
            progress(0.05, desc="Reading your peptides")
        stage("read", 0, 1)
        parsed, digest, notes = _parse_input(file_path, text, cfg)
        if not parsed.records:
            problems = _bullets([str(i) for i in parsed.issues]) or "<ul><li>no peptides found</li></ul>"
            out.status_html = banner("error", f"<b>No valid peptides.</b>{problems}")
            return out
        if progress:
            progress(0.2, desc=f"Screening {len(parsed.records):,} peptides (large sets take a minute)")
        result = api.screen_parsed(parsed, cfg, digest, on_stage=stage)
    except datasets.UploadError as exc:
        out.status_html = banner("error", escape(str(exc)))
        return out
    except Exception as exc:  # noqa: BLE001 - a web page must show a message, never a stack trace
        out.status_html = banner("error", f"Could not screen the input: {escape(str(exc))}")
        return out

    if progress:
        progress(0.8, desc="Drawing charts and writing files")
    stage("charts", 0, 1)
    c = result.provenance["counts"]
    pareto = sum(1 for r in result.rows if r.get("pareto"))
    best = result.rows[0] if result.rows else {}
    out.tiles_html = tiles([
        (f"{c['records_screened']:,}", "peptides screened", f"{c['records_rejected']} rejected"),
        (f"{c['pass_filters']:,}", "pass property filters", "length, charge, residues"),
        (f"{pareto:,}", "on the Pareto front", "no other peptide is better on every objective"),
        (f"{c['shortlist']:,}", "diverse shortlist", "at most 2 per similarity cluster"),
        (f"{best.get('weighted_score', 0):.2f}" if best else "-", "top weighted score", "predicted, not measured"),
    ])
    issues = [str(i) for i in result.issues] + list(result.notes)
    status = banner("warn", f"<b>Predicted, not measured.</b> {escape(DISCLAIMER)}<br><small>{escape(predicted_by(result.provenance))}</small>")
    if notes:
        status += banner("info", _bullets(notes))
    if issues:
        status += banner("warn", "<b>Notes and input problems</b>" + _bullets(issues))
    out.status_html = status
    out.figures = charts.result_figures(result.rows, result.weights_used)
    out.table = [[_fmt_cell(r.get(col)) for col in TABLE_COLUMNS] for r in result.rows[:TOP_ROWS_SHOWN]]
    out.peptide_ids = [str(r["id"]) for r in result.rows[:TOP_ROWS_SHOWN]]
    out.result = result
    stage("report", 0, 1)
    d = _tmpdir()
    out.csv_path = str(d / "pepscout_results.csv")
    write_csv(result, Path(out.csv_path))
    out.html_path = str(d / "pepscout_report.html")
    Path(out.html_path).write_text(reportgen.render_report(result, generated=__import__("datetime").date.today().isoformat()),
                                     encoding="utf-8", newline="\n")
    stage("done", 1, 1)
    return out


# ---------------------------------------------------------------- animated progress
STAGES = [
    ("read", "Read", "Reading and checking your peptides"),
    ("predict", "Predict", "Running activity and safety predictors"),
    ("profile", "Profile", "Gut liability, producibility, fate and detectability for each peptide"),
    ("rank", "Rank", "Pareto front, weighted score and weight-sensitivity"),
    ("cluster", "Diversify", "Grouping look-alikes so the shortlist is diverse"),
    ("charts", "Chart", "Drawing the charts"),
    ("report", "Report", "Writing CSV and the HTML report"),
]
_STAGE_ORDER = {k: n for n, (k, _, _) in enumerate(STAGES)}
_STAGE_ORDER["finish"] = _STAGE_ORDER["cluster"]
_STAGE_ORDER["done"] = len(STAGES)


def tracker_html(stage: str, done: int, total: int, elapsed: float, n_peptides: int = 0) -> str:
    """Animated pipeline tracker: finished steps tick, the current step pulses, a bar shimmers."""
    cur = _STAGE_ORDER.get(stage, 0)
    steps = []
    for n, (key, label, _) in enumerate(STAGES):
        state = "done" if n < cur else "now" if n == cur else "todo"
        mark = "&#10003;" if state == "done" else str(n + 1)
        steps.append(f'<div class="ps-step ps-{state}"><span class="ps-dot">{mark}</span><span>{escape(label)}</span></div>')
    sub = (cur + (done / total if total else 0)) / len(STAGES) if cur < len(STAGES) else 1.0
    msg = STAGES[cur][2] if cur < len(STAGES) else "Finished"
    count = f" ({done:,} of {total:,})" if stage == "profile" and total > 1 else ""
    return (f'<div class="ps-run"><div class="ps-steps">{"".join(steps)}</div>'
            f'<div class="ps-bar"><div class="ps-fill" style="width:{min(100, sub * 100):.1f}%"></div></div>'
            f'<div class="ps-runmsg"><span class="ps-spin"></span>{escape(msg)}{count}'
            f'<span class="ps-time">{elapsed:.0f}s elapsed</span></div></div>')


def screen_stream(file_path: Optional[str], text: str, panel: str):
    """Generator for the UI: yields ('tracker', html) while screening runs in a thread, then ('done', outcome)."""
    import threading
    import time

    state = {"stage": "read", "done": 0, "total": 1}
    box: Dict[str, ScreenOutcome] = {}

    def cb(name, done, total):
        state.update(stage=name, done=done, total=total)

    def work():
        box["out"] = screen_flow(file_path, text, panel, on_stage=cb)

    th = threading.Thread(target=work, daemon=True)
    t0 = time.time()
    th.start()
    last = None
    while th.is_alive():
        snap = (state["stage"], state["done"], int(time.time() - t0))
        if snap != last:
            yield "tracker", tracker_html(state["stage"], state["done"], state["total"], time.time() - t0)
            last = snap
        time.sleep(0.2)
    th.join()
    yield "done", box["out"]


def peptide_detail(result, pid: Optional[str]) -> str:
    """Facts + single-peptide charts for one screened peptide (HTML)."""
    if result is None or not pid:
        return banner("info", "Pick a peptide above to see its objective profile, helical wheel and liability map.")
    row = next((r for r in result.rows if str(r["id"]) == str(pid)), None)
    if row is None:
        return banner("error", "That peptide is not in the current results.")
    figs = charts.peptide_figures(row)
    facts = [
        ("Rank", row.get("rank")), ("Weighted score", row.get("weighted_score")), ("Length", row.get("length")),
        ("Net charge", row.get("charge")), ("Mass (Da)", row.get("mass_da")),
        ("Hydrophobic moment", row.get("moment")), ("Haemolysis proxy", row.get("pred_haemolysis_haemolysis_proxy")),
        ("Fate category", row.get("fate_category")), ("Passes filters", "yes" if row.get("passes_filters") else "no"),
    ]
    cells = "".join(f'<div class="ps-fact"><span>{escape(k)}</span><b>{escape(str(v))}</b></div>' for k, v in facts)
    notes = f'<p class="ps-cap">Filter notes: {escape(str(row["filter_notes"]))}</p>' if row.get("filter_notes") else ""
    return (f'<h3 class="ps-h3">{escape(str(row["id"]))}</h3><code class="ps-seq">{escape(str(row["sequence"]))}</code>'
            f'<div class="ps-facts">{cells}</div>{notes}'
            f'<div class="ps-grid">{figure_card(figs["radar"])}{figure_card(figs["wheel"])}</div>'
            f'{figure_card(figs["liability"])}')


# ---------------------------------------------------------------- download / load panel
class TaskProgress:
    """Progress sink with Gradio's call shape: ``progress(fraction, desc=...)``. ``fraction`` None = unknown length.

    Raises ``Cancelled`` inside the worker thread once ``cancelled`` is set (the user pressed Cancel).
    """

    def __init__(self) -> None:
        self.fraction: Optional[float] = None
        self.message = "Starting"
        self.cancelled = False

    def __call__(self, fraction=None, desc=None, **_kw):
        if self.cancelled:
            raise Cancelled()
        if desc:
            self.message = str(desc)
        self.fraction = None if fraction is None else max(0.0, min(1.0, float(fraction)))

    def tqdm(self, iterable=None, **_kw):   # Gradio's progress.tqdm(...) shape
        return iterable


class Cancelled(Exception):
    pass


_DL_PHASES = ["Connect", "Download", "Clean", "Ready"]


def download_panel_html(title: str, message: str, fraction: Optional[float], elapsed: float) -> str:
    """Large animated panel for downloads and uploads: ring with percent (or a spinning ring when the length is
    unknown), what is happening in words, elapsed time and a rough time left."""
    r, circ = 54, 2 * 3.14159265 * 54
    if fraction is None:
        ring = (f'<svg class="ps-ring ps-ring-spin" viewBox="0 0 140 140" aria-hidden="true"><circle cx="70" cy="70" r="{r}" class="ps-ring-bg"/>'
                f'<circle cx="70" cy="70" r="{r}" class="ps-ring-fg" stroke-dasharray="{circ * 0.28:.1f} {circ:.1f}"/></svg>')
        centre, phase = "&hellip;", 1
        eta = ""
    else:
        ring = (f'<svg class="ps-ring" viewBox="0 0 140 140" aria-hidden="true"><circle cx="70" cy="70" r="{r}" class="ps-ring-bg"/>'
                f'<circle cx="70" cy="70" r="{r}" class="ps-ring-fg" transform="rotate(-90 70 70)" '
                f'stroke-dasharray="{circ * fraction:.1f} {circ:.1f}"/></svg>')
        centre = f"{fraction * 100:.0f}%"
        phase = 0 if fraction < 0.03 else 1 if fraction < 0.65 else 2 if fraction < 0.98 else 3
        eta = (f"about {max(1, round(elapsed * (1 - fraction) / fraction))} s left" if fraction > 0.05 and elapsed > 3 else "")
    chips = "".join(f'<span class="ps-phase{" ps-on" if n == phase else " ps-past" if n < phase else ""}">{p}</span>'
                    for n, p in enumerate(_DL_PHASES))
    return (f'<div class="ps-dl" role="status" aria-live="polite"><div class="ps-ringbox">{ring}<b class="ps-ringtxt">{centre}</b></div>'
            f'<div class="ps-dltext"><div class="ps-dltitle">{escape(title)}</div><div class="ps-dlmsg">{escape(message)}</div>'
            f'<div class="ps-phases">{chips}</div>'
            f'<div class="ps-dlmeta">{elapsed:.0f} s elapsed{" &middot; " + eta if eta else ""}'
            f' &middot; the download keeps going if you switch sections</div></div></div>')


def load_stream(title: str, work):
    """Run ``work(progress)`` in a thread. Yields ("panel", html) while it runs, then ("done", result).

    ``work`` receives a TaskProgress. If the consumer is cancelled (generator closed), the worker is told to stop.
    """
    import threading
    import time

    prog = TaskProgress()
    box: Dict[str, object] = {}

    def run():
        try:
            box["out"] = work(prog)
        except Cancelled:
            box["cancelled"] = True
        except Exception as exc:   # noqa: BLE001 - shown to the user, never swallowed silently
            box["error"] = exc

    th = threading.Thread(target=run, daemon=True)
    t0 = time.time()
    th.start()
    try:
        last = None
        while th.is_alive():
            snap = (prog.message, prog.fraction, int(time.time() - t0))
            if snap != last:
                yield "panel", download_panel_html(title, prog.message, prog.fraction, time.time() - t0)
                last = snap
            time.sleep(0.25)
        th.join()
    except GeneratorExit:
        prog.cancelled = True
        raise
    if "error" in box:
        raise box["error"]   # type: ignore[misc]
    yield "done", box.get("out")


# ---------------------------------------------------------------- datasets
@dataclass
class DatasetOutcome:
    status_html: str = ""
    tiles_html: str = ""
    figures: Dict[str, str] = field(default_factory=dict)
    rows: List[Tuple[str, str, int]] = field(default_factory=list)  # (id, sequence, label) for the suggester
    preview: List[list] = field(default_factory=list)
    clean_files: List[str] = field(default_factory=list)
    clean_csv: Optional[str] = None
    labels_csv: Optional[str] = None


def dataset_flow(file_path: Optional[str], panel: str, progress=None) -> DatasetOutcome:
    out = DatasetOutcome()
    if not file_path:
        out.status_html = banner("info", "Upload a CSV/TSV with a <b>sequence</b> column and a label column, "
                                         "or a raw MIC table. Or press <b>Use the SYNTHETIC demo set</b>.")
        return out
    try:
        cfg = load_config(panel)
        info = datasets.sniff(file_path)
        msg = banner("info", f"<b>{escape(Path(file_path).name)}</b>: {escape(info.message)}")
        if info.warnings:
            msg += banner("warn", _bullets(info.warnings))
        if info.kind in ("peptides", "fasta", "unknown"):
            if info.kind == "unknown":
                out.status_html = msg + banner("error", "This file cannot be used as a dataset. " + escape(info.message))
            else:
                out.status_html = msg + banner("warn", "No label column, so there is nothing to learn from. "
                                                        "Use the <b>Screen</b> tab to rank these peptides, or add a column "
                                                        "named <code>active</code> with 1/0.")
            return out
        notes: List[str] = []
        figures: Dict[str, str] = {}
        if info.kind == "raw_mic":
            if progress:
                progress(0.2, desc="Cleaning the MIC table (units, ranges, duplicates, labels)")
            d = _tmpdir()
            report = clean_raw(file_path, cfg, d)
            out.clean_csv, out.labels_csv = str(d / "peptides_clean.csv"), str(d / "labels.csv")
            out.clean_files = [out.clean_csv, out.labels_csv, str(d / "cleaning_report.json")]
            joined = load_dataset(out.clean_csv, out.labels_csv)
            rows = [(r["id"], r["sequence"], r["active"]) for r in joined]
            dropped = report["rows_dropped"]
            notes.append(f"cleaning kept {report['clean_rows']:,} of {report['rows_in']:,} rows; "
                         f"{report['labelled_rows']:,} labelled for '{panel}' at a cut-off of {report['label_cutoff_um']} uM "
                         "(an unconfirmed PROPOSAL until the science lead signs it off)")
            notes += [f"dropped {v:,}: {k.replace('_', ' ')}" for k, v in dropped.items()]
            mics = [r["mic_um"] for r in joined]
            figures["mic"] = charts.histogram_svg([math.log10(m) for m in mics if m > 0],
                                                  "MIC distribution of labelled peptides", "log10 MIC (uM)",
                                                  marker=math.log10(report["label_cutoff_um"]),
                                                  marker_label=f"cut-off {report['label_cutoff_um']} uM")
            figures["organisms"] = charts.bar_counts_svg(
                dict(sorted(report["organisms"].items(), key=lambda kv: -kv[1])[:8]), "Organisms in the cleaned table", "Rows")
        else:
            rows, notes = datasets.labelled_from_table(file_path)
        if not rows:
            out.status_html = msg + banner("error", "No usable labelled rows were left after cleaning." + _bullets(notes))
            return out
        counts = datasets.summarize_labels(rows)
        from .features import describe
        sample = rows[:20000]
        desc = [(describe(s), y) for _, s, y in sample]
        figures["balance"] = charts.bar_counts_svg({"inactive": counts["inactive"], "active": counts["active"]},
                                                   "Class balance", "Peptides")
        figures["length"] = charts.histogram_svg([d["length"] for d, _ in desc], "Peptide length", "Residues", bins=15)
        figures["charge_act"] = charts.histogram_svg([d["charge"] for d, y in desc if y == 1],
                                                     "Net charge of ACTIVE peptides", "Charge", bins=15)
        figures["charge_inact"] = charts.histogram_svg([d["charge"] for d, y in desc if y == 0],
                                                       "Net charge of INACTIVE peptides", "Charge", bins=15)
        if progress:
            progress(0.7, desc="Checking whether a model can learn this data (held-out clusters)")
        m_auc, b_auc, why = (None, None, "")
        if len(rows) <= datasets.MAX_ROWS and min(counts.values()) >= 5:
            m_auc, b_auc, why = check_model([(s, y) for _, s, y in rows[:4000]], cfg, cfg["seed"])
        verdict = ""
        if m_auc is not None:
            ok = m_auc >= 0.6 and m_auc > b_auc
            verdict = banner("ok" if ok else "warn",
                             f"<b>Learnability check (clusters held out):</b> model AUROC {m_auc:.2f} versus charge baseline "
                             f"{b_auc:.2f}. " + ("The data carries a learnable signal; suggestions are worth testing."
                                                 if ok else "No clear signal beyond charge: treat any suggestion as a weak guess."))
        elif why:
            verdict = banner("warn", f"Learnability check skipped: {escape(why)}")
        elif min(counts.values()) < 5:
            verdict = banner("warn", "Fewer than 5 peptides in one class: too little to learn from.")
        out.rows = rows
        out.figures = figures
        out.tiles_html = tiles([
            (f"{len(rows):,}", "labelled peptides", "after cleaning"),
            (f"{counts['active']:,}", "active", f"{100 * counts['active'] / len(rows):.0f}% of the set"),
            (f"{counts['inactive']:,}", "inactive", ""),
            (f"{m_auc:.2f}" if m_auc is not None else "n/a", "held-out AUROC", "model on unseen clusters"),
        ])
        out.status_html = msg + (banner("info", _bullets(notes)) if notes else "") + verdict
        out.preview = [[i, s, y] for i, s, y in rows[:200]]
    except (datasets.UploadError, DataPrepError, BenchmarkError) as exc:
        out.status_html = banner("error", escape(str(exc)))
    except Exception as exc:  # noqa: BLE001
        out.status_html = banner("error", f"Could not read the dataset: {escape(str(exc))}")
    return out


def demo_dataset_path() -> str:
    path = _tmpdir() / "SYNTHETIC_demo_labelled.csv"
    datasets.write_synthetic_labelled_csv(path)
    return str(path)


# ---------------------------------------------------------------- suggester
@dataclass
class SuggestOutcome:
    status_html: str = ""
    table: List[list] = field(default_factory=list)
    text: str = ""
    csv_path: Optional[str] = None


def suggest_flow(rows: Sequence[Tuple[str, str, int]], panel: str, n: int, progress=None) -> SuggestOutcome:
    out = SuggestOutcome()
    if not rows:
        out.status_html = banner("info", "Load a labelled dataset in the <b>Dataset</b> tab first. "
                                         "Suggestions are learned from your data, never invented from nothing.")
        return out
    try:
        cfg = load_config(panel)
        if progress:
            progress(0.15, desc="Training and checking the model, then proposing guarded variants")
        res: SuggestResult = suggest(rows, cfg, n=int(n), seed=cfg["seed"])
    except Exception as exc:  # noqa: BLE001
        out.status_html = banner("error", f"Could not make suggestions: {escape(str(exc))}")
        return out
    head = ""
    if res.model_auroc is not None:
        head = (f"Model checked on held-out clusters: AUROC <b>{res.model_auroc:.2f}</b> "
                f"(charge baseline {res.baseline_auroc:.2f}), trained on {res.n_train:,} peptides "
                f"({res.n_actives:,} active). ")
    kind = "ok" if res.reliable else "warn"
    out.status_html = banner(kind, head + "Every suggestion keeps the haemolysis-risk proxy at or below its parent's, "
                                          "passes the panel filters, adds no cysteine and is not already in your data. "
                                          "<b>These are hypotheses for a lab to test.</b>")
    if res.notes:
        out.status_html += banner("warn", _bullets(res.notes))
    if res.rejected:
        why = ", ".join(f"{k}: {v:,}" for k, v in sorted(res.rejected.items(), key=lambda kv: -kv[1]))
        out.status_html += banner("info", f"Candidates removed by the guard rails: {escape(why)}.")
    rows_out = [s.as_row() for s in res.suggestions]
    out.table = [[r[c] for c in SUGGEST_COLUMNS] for r in rows_out]
    out.text = "\n".join(f"sug{n + 1:02d}_{s.parent_id},{s.sequence}" for n, s in enumerate(res.suggestions))
    if rows_out:
        import csv
        p = _tmpdir() / "pepscout_suggestions.csv"
        with open(p, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows_out[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows_out)
        out.csv_path = str(p)
    return out


# ---------------------------------------------------------------- full benchmark (clean MIC tables only)
def benchmark_flow(clean_csv: Optional[str], labels_csv: Optional[str], panel: str) -> Tuple[str, Dict[str, str]]:
    if not clean_csv or not labels_csv:
        return banner("info", "The full benchmark needs a <b>raw MIC table</b> (sequence, organism, mic_value, unit) "
                              "so that labels come with provenance. Load one in the Dataset tab first."), {}
    try:
        cfg = load_config(panel)
        n = len(load_dataset(clean_csv, labels_csv))
        if n > 4000:
            return banner("warn", f"{n:,} labelled rows is more than the web app benchmarks (4,000). "
                                  "Run <code>pepscout benchmark</code> locally."), {}
        d = _tmpdir()
        res = run_benchmark(clean_csv, labels_csv, cfg, d, n_boot=200)
    except (BenchmarkError, ValueError) as exc:
        return banner("error", escape(str(exc))), {}
    except Exception as exc:  # noqa: BLE001
        return banner("error", f"Benchmark failed: {escape(str(exc))}"), {}
    rows = []
    for name, m in res["metrics"].items():
        a = m.get("auroc")
        if a:
            rows.append(f"<tr><td>{escape(name)}</td><td>{a[0]:.3f}</td><td>{a[1]:.3f} to {a[2]:.3f}</td></tr>")
    table = ("<table class='ps-table'><tr><th>Predictor</th><th>AUROC (held-out clusters)</th><th>95% bootstrap interval</th></tr>"
             + "".join(rows) + "</table>")
    msg = banner("warn" if res["synthetic"] else "ok",
                 f"Train {res['n_train']:,} / test {res['n_test']:,}. " + ("<b>Synthetic data: these numbers say nothing "
                 "about real peptides.</b>" if res["synthetic"] else "A model is only useful if it clearly beats the charge baseline.")) + table
    figs = {}
    for name in ("roc.svg", "precision_at_k.svg"):
        f = Path(d) / name
        if f.exists():
            figs[name] = f.read_text(encoding="utf-8")
    return msg, figs


# ---------------------------------------------------------------- data session: download / upload -> inspect -> select
@dataclass
class DataSession:
    """What the user has loaded: a table of peptides to screen, optionally with labels for learning."""
    screen_path: Optional[str] = None             # CSV/FASTA fed to the Screen step
    labelled: List[Tuple[str, str, int]] = field(default_factory=list)
    context: Dict[str, object] = field(default_factory=dict)   # source, citation, terms, filters, retrieval_date
    label: str = ""                               # short description for the header chip
    n_peptides: int = 0
    clean_csv: Optional[str] = None
    labels_csv: Optional[str] = None
    notes: List[str] = field(default_factory=list)


def _write_peptide_csv(rows: Sequence[Tuple[str, str]], source: str, controls=()) -> str:
    import csv
    p = _tmpdir() / "peptides_to_screen.csv"
    with open(p, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["id", "sequence", "source", "role"])
        for i, s in rows:
            w.writerow([i, s, source, ""])
        for c in controls:
            w.writerow([c.id, c.sequence, c.source, c.role])
    return str(p)


def load_upload(file_path: Optional[str], panel: str, progress=None) -> Tuple[DataSession, str]:
    """Upload path: any CSV/TSV/FASTA. Returns (session, status_html)."""
    sess = DataSession()
    if not file_path:
        return sess, banner("info", "Choose a file first.")
    try:
        info = datasets.sniff(file_path)
    except datasets.UploadError as exc:
        return sess, banner("error", escape(str(exc)))
    name = Path(file_path).name
    status = banner("info", f"<b>{escape(name)}</b>: {escape(info.message)}")
    if info.warnings:
        status += banner("warn", _bullets(info.warnings))
    cfg = load_config(panel)
    sess.context = {"source": f"uploaded file {name}", "filters": []}
    sess.label = name
    if info.kind in ("labelled", "raw_mic"):
        out = dataset_flow(file_path, panel, progress)
        status += out.status_html
        sess.labelled = out.rows
        sess.clean_csv, sess.labels_csv = out.clean_csv, out.labels_csv
        if info.kind == "raw_mic":
            sess.context["filters"] = __import__("pepscout.sources", fromlist=["x"]).ManualFilters().describe(cfg)
        if out.rows:
            sess.screen_path = _write_peptide_csv([(i, s) for i, s, _ in out.rows], f"labelled set {name}")
        else:
            sess.screen_path = file_path if info.kind == "labelled" else None
    elif info.kind in ("peptides", "fasta"):
        sess.screen_path = file_path
    else:
        return sess, status + banner("error", escape(info.message))
    if sess.screen_path:
        try:
            sess.n_peptides = len(datasets.peptides_from_table(sess.screen_path, max_length=cfg["max_input_length"]).records)
        except datasets.UploadError as exc:
            status += banner("error", escape(str(exc)))
    return sess, status


def load_apd(category: str, panel: str, fetch=None, progress=None) -> Tuple[DataSession, str]:
    from . import sources
    sess = DataSession()
    if progress:
        progress(None, f"Downloading the APD list '{category}'")
    try:
        text, prov = sources.fetch_apd(category, **({"fetch": fetch} if fetch else {}))
    except sources.SourceError as exc:
        return sess, banner("error", escape(str(exc)))
    cfg = load_config(panel)
    parsed = parse_text(text, max_length=cfg["max_input_length"])
    info = sources.SOURCES["apd"]
    sess.screen_path = _write_peptide_csv([(r.id, r.sequence) for r in parsed.records], f"APD {category}")
    sess.n_peptides = len(parsed.records)
    sess.label = f"APD: {category}"
    sess.context = {"source": f"APD (UNMC) list '{category}'", "retrieval_date": prov["retrieval_date"],
                    "terms": info.terms_note, "citation": info.citation, "filters": sources.ManualFilters().describe(cfg)}
    sess.notes = [str(i) for i in parsed.issues[:20]]
    msg = banner("ok", f"Downloaded <b>{sess.n_peptides:,}</b> peptides from <b>{escape(category)}</b> "
                       f"({parsed.n_rejected} rejected by the checks).")
    msg += banner("warn", "APD lists hold peptides with known activity only: no MIC values and no inactive peptides. "
                          "They can be <b>screened and ranked</b>, but cannot train or test a model by themselves. "
                          + escape(info.terms_note))
    return sess, msg


def load_dbaasp(species: str, max_n, panel: str, min_len: int, max_len: int, progress=None, fetch=None):
    """``max_n`` of None, 0 or "all" downloads every available peptide."""
    from . import sources
    sess = DataSession()
    cfg = load_config(panel)
    limit = None if (max_n is None or str(max_n).lower() == "all" or not int(max_n)) else int(max_n)
    try:
        kw = {"fetch": fetch} if fetch else {}
        res = sources.fetch_dbaasp(species, limit, species_match=cfg["organism_match"] or [species],
                                   progress=(lambda f, m: progress(0.05 + 0.6 * f, desc=m)) if progress else None, **kw)
    except (sources.SourceError, ValueError) as exc:
        return sess, banner("error", escape(str(exc)) + "<br>You can always download a file from the DBAASP website and use "
                                                       "<b>Upload</b> instead.")
    raw = _tmpdir() / "dbaasp_raw.csv"
    kept = sources.write_raw_csv(res.rows, raw, int(min_len), int(max_len))
    info = sources.SOURCES["dbaasp"]
    msg = banner("info", f"DBAASP returned <b>{res.n_peptides:,}</b> peptides; <b>{len(res.rows):,}</b> MIC records for "
                         f"{escape(species)}; <b>{kept:,}</b> inside the {int(min_len)}-{int(max_len)} residue window."
                         + _bullets(res.notes))
    if not kept:
        return sess, msg + banner("error", "No usable MIC rows. Try a different organism name, a wider length window, or Upload.")
    out = dataset_flow(str(raw), panel, progress)
    sess.labelled, sess.clean_csv, sess.labels_csv = out.rows, out.clean_csv, out.labels_csv
    sess.n_peptides = len({s for _, s, _ in out.rows})
    uniq = list(dict.fromkeys((i, s) for i, s, _ in out.rows))
    sess.screen_path = _write_peptide_csv(uniq, "DBAASP (cleaned)") if uniq else None
    sess.label = f"DBAASP: {species}"
    sess.context = {"source": f"DBAASP, target species '{species}', " + (f"up to {limit:,} peptides" if limit else "all available peptides"),
                    "retrieval_date": __import__("datetime").date.today().isoformat(), "terms": info.terms_note,
                    "citation": info.citation, "filters": sources.ManualFilters(int(min_len), int(max_len)).describe(cfg)}
    return sess, msg + out.status_html


def inspect_session(sess: DataSession, panel: str) -> Tuple[str, Dict[str, str], List[list]]:
    """Tiles, charts and a preview table for the loaded peptides (before any screening)."""
    if not sess or not sess.screen_path:
        return banner("info", "Nothing loaded yet. Download from a database or upload a file in the <b>Data</b> section."), {}, []
    from .features import describe
    cfg = load_config(panel)
    try:
        parsed = datasets.peptides_from_table(sess.screen_path, max_length=cfg["max_input_length"])
    except datasets.UploadError as exc:
        return banner("error", escape(str(exc))), {}, []
    recs = parsed.records
    if not recs:
        return banner("error", "No valid peptides in this dataset." + _bullets([str(i) for i in parsed.issues])), {}, []
    sample = recs[:20000]
    desc = [dict(describe(r.sequence), id=r.id, sequence=r.sequence) for r in sample]
    win = cfg["filters"]
    from .pipeline import check_filters
    inside = sum(1 for d in desc if not check_filters(d["sequence"], d, win))
    lens = sorted(d["length"] for d in desc)
    chg = sorted(d["charge"] for d in desc)
    tl = tiles([
        (f"{len(recs):,}", "valid peptides", f"{parsed.n_rejected} rejected"),
        (f"{lens[0]}-{lens[-1]}", "length range", f"median {lens[len(lens) // 2]}"),
        (f"{chg[len(chg) // 2]:+.1f}", "median net charge", "K,R +1; D,E -1"),
        (f"{100 * inside / len(desc):.0f}%", "inside panel window", f"{inside:,} of {len(desc):,}"),
        (f"{len(sess.labelled):,}" if sess.labelled else "none", "labelled peptides", "needed for the suggester"),
    ])
    figs = {
        "length": charts.histogram_svg(lens, "Peptide length", "Residues", bins=15),
        "charge": charts.histogram_svg(chg, "Net charge at pH 7", "Charge", bins=15),
        "space": charts.property_scatter_svg(desc, title="Property space of the loaded peptides"),
    }
    status = banner("info", f"<b>Source:</b> {escape(str(sess.context.get('source', 'upload')))}")
    if parsed.issues:
        status += banner("warn", "<b>Rows that were skipped</b>" + _bullets([str(i) for i in parsed.issues]))
    preview = [[d["id"], d["sequence"], d["length"], d["charge"], d["hydrophobic_fraction"], d["moment"]] for d in desc[:200]]
    return tl + status, figs, preview


def select_samples(sess: DataSession, panel: str, n: int, mode: str, seed: int = 42, n_controls: int = 0) -> Tuple[DataSession, str]:
    """Choose what to screen: first n, a random n (fixed seed), or only peptides inside the panel's property window."""
    import random
    from dataclasses import replace
    from .features import describe
    from .pipeline import check_filters
    if not sess or not sess.screen_path:
        return sess, banner("info", "Load data first.")
    cfg = load_config(panel)
    recs = datasets.peptides_from_table(sess.screen_path, max_length=cfg["max_input_length"]).records
    pool = list(recs)
    if mode.startswith("Only inside"):
        pool = [r for r in pool if not check_filters(r.sequence, describe(r.sequence), cfg["filters"])]
    if mode.startswith("Random"):
        random.Random(seed).shuffle(pool)
    chosen = pool[: max(1, min(int(n or len(pool)), MAX_WEB_PEPTIDES))]
    if not chosen:
        return sess, banner("error", "No peptides match that choice.")
    controls = datasets.heldout_actives(sess.labelled, cfg, int(n_controls or 0), seed) if sess.labelled else []
    new = replace(sess, screen_path=_write_peptide_csv(
        [(r.id, r.sequence) for r in chosen], sess.label or "selection", controls), n_peptides=len(chosen) + len(controls))
    extra = (f" plus <b>{len(controls)}</b> held-out known actives as positive controls (taken from the data, shown separately)"
             if controls else "")
    return new, banner("ok", f"Selected <b>{len(chosen):,}</b> of {len(recs):,} peptides to screen ({escape(mode.lower())}"
                             f"{', seed ' + str(seed) if mode.startswith('Random') else ''}){extra}.")
