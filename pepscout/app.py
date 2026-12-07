"""Paste-and-click web interface (Gradio). Works in a phone browser.

Install with ``pip install "pepscout[app]"`` and run ``pepscout app`` or ``python app.py``.
Privacy: only peptide sequences are accepted and PepScout stores nothing. Gradio
may keep the temporary download file until the server restarts.
"""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import List

from . import api
from .config import available_panels
from .messages import DISCLAIMER
from .report import render_html, write_csv

PLACEHOLDER = "GIGKFLHSAKKFGKAFVGEIMNS\nmy_peptide,KWKLFKKIEKVGQNIRDGIIKAGPAVAVVGQATQIAK"
TABLE_COLUMNS = ["rank", "id", "sequence", "length", "charge", "weighted_score", "passes_filters", "shortlist"]


def run_screen(text: str, panel: str):
    """Return (status markdown, table rows, report html, csv path). Never raises on bad input."""
    if not (text or "").strip():
        return "Paste at least one peptide sequence.", [], "", None
    try:
        result = api.screen_text(text, panel)
    except Exception as exc:  # noqa: BLE001 - the UI must show a message, never a stack trace
        return f"Could not screen the input: {exc}", [], "", None
    if not result.rows:
        problems = "\n".join(f"- {i}" for i in result.issues) or "- no valid peptides found"
        return f"**No valid peptides.**\n\n{problems}", [], "", None
    c = result.provenance["counts"]
    status = (f"Screened **{c['records_screened']}** peptide(s); rejected {c['records_rejected']}; "
              f"{c['pass_filters']} pass the property filters.\n\n*{DISCLAIMER}*")
    if result.issues:
        status += "\n\nInput problems:\n" + "\n".join(f"- {i}" for i in result.issues)
    table: List[list] = [[("yes" if r[c] is True else "no" if r[c] is False else r[c]) for c in TABLE_COLUMNS]
                         for r in result.rows]
    tmp = Path(tempfile.mkdtemp(prefix="pepscout_")) / "results.csv"
    write_csv(result, tmp)
    return status, table, render_html(result), str(tmp)


def build_interface():
    import gradio as gr  # optional dependency, imported lazily so the core stays light

    with gr.Blocks(title="PepScout") as demo:
        gr.Markdown(
            "# PepScout\nRank peptides for deployment-aware screening. **Predicted, not measured.** "
            "Paste one sequence per line (or `id,SEQUENCE`), or FASTA. Nothing you paste is stored by PepScout."
        )
        text = gr.Textbox(label="Peptide sequences", lines=8, value=PLACEHOLDER)
        panel = gr.Dropdown(choices=available_panels(), value="klebsiella", label="Pathogen panel")
        go = gr.Button("Screen", variant="primary")
        status = gr.Markdown()
        table = gr.Dataframe(headers=TABLE_COLUMNS, label="Ranked table (predicted / heuristic values)", interactive=False)
        csv_file = gr.File(label="Download CSV")
        report = gr.HTML(label="Full report")
        go.click(run_screen, inputs=[text, panel], outputs=[status, table, report, csv_file])
    return demo


def launch(host: str = "127.0.0.1", port: int = 7860, share: bool = False) -> None:
    try:
        demo = build_interface()
    except ImportError as exc:
        raise SystemExit("The web app needs Gradio: pip install 'pepscout[app]'") from exc
    demo.launch(server_name=host, server_port=port, share=share)
