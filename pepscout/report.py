"""Outputs: ranked CSV, self-contained HTML report, JSON provenance.

The HTML makes no external requests (no fonts, scripts or images from the web),
so it works offline and on slow links. Every predicted value is labelled with
its tool; the disclaimer appears at the top and bottom.
"""
from __future__ import annotations

import csv
import json
from html import escape
from pathlib import Path
from typing import Dict, Optional

from .messages import (DETECT_SENTENCE, DISCLAIMER, FATE_SENTENCE, GUT_SENTENCE, NOT_AVAILABLE,
                       SAFETY_PROXY_SENTENCE)
from .pipeline import OBJECTIVES, ScreenResult


def _cell(value) -> str:
    if value is None:
        return NOT_AVAILABLE
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def write_csv(result: ScreenResult, path) -> None:
    """Ranked table. LF line endings and fixed rounding keep reruns byte-identical."""
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(result.columns)
        for row in result.rows:
            w.writerow([_cell(row.get(c)) for c in result.columns])


def write_provenance(result: ScreenResult, path) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(result.provenance, fh, indent=2, sort_keys=True)
        fh.write("\n")


def write_issues(result: ScreenResult, path) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for issue in result.issues:
            fh.write(str(issue) + "\n")


_CSS = """
:root{color-scheme:light dark;--bg:#fff;--fg:#1a1a1a;--mut:#555;--line:#d9d9d9;--card:#f7f7f7;--warn:#fff3cd;--warnfg:#5c4400}
@media (prefers-color-scheme:dark){:root{--bg:#161616;--fg:#eee;--mut:#aaa;--line:#3a3a3a;--card:#202020;--warn:#3d3200;--warnfg:#ffe69c}}
*{box-sizing:border-box}body{margin:0;padding:0 16px 32px;max-width:1100px;margin-inline:auto;font:15px/1.5 system-ui,sans-serif;background:var(--bg);color:var(--fg)}
h1{font-size:1.4rem;margin:1rem 0 .2rem}h2{font-size:1.15rem;margin:1.6rem 0 .5rem}
.banner{background:var(--warn);color:var(--warnfg);padding:10px 12px;border-radius:6px;margin:12px 0}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13px}
th,td{border-bottom:1px solid var(--line);padding:4px 8px;text-align:left;white-space:nowrap}
th{position:sticky;top:0;background:var(--card)}
details{background:var(--card);border:1px solid var(--line);border-radius:6px;margin:8px 0;padding:6px 10px}
summary{cursor:pointer;font-weight:600}code,pre{font-family:ui-monospace,monospace;font-size:12px}
pre{overflow-x:auto;background:var(--card);padding:8px;border-radius:6px}
.kv{display:grid;grid-template-columns:max-content 1fr;gap:2px 14px;margin:6px 0}.kv dt{color:var(--mut)}.kv dd{margin:0;overflow-wrap:anywhere}
.mut{color:var(--mut);font-size:13px}ul{padding-left:1.2rem}
"""

_SUMMARY_COLS = ["rank", "id", "sequence", "length", "charge", "weighted_score", "passes_filters", "pareto", "shortlist"]


def _table(rows, cols) -> str:
    head = "".join(f"<th>{escape(c)}</th>" for c in cols)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(_cell(r.get(c)))}</td>" for c in cols) + "</tr>" for r in rows
    )
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def _card(row: dict, result: ScreenResult) -> str:
    pred_cols = [c for c in result.columns if c.startswith("pred_")]
    rank = row["rank"] if row["rank"] is not None else "unranked"
    flags = []
    if not row["passes_filters"]:
        flags.append("fails filters")
    if row["pareto"]:
        flags.append("Pareto")
    if row["shortlist"]:
        flags.append("shortlist")
    title = f'#{rank} {escape(row["id"])} {" · ".join(flags)}'
    parts = [f"<details><summary>{title}</summary>"]
    parts.append(f'<p><code>{escape(row["sequence"])}</code></p>')
    kv = [
        ("Computed properties", f'length {row["length"]}, mass {row["mass_da"]} Da, charge {row["charge"]}, '
                                f'hydrophobic fraction {row["hydrophobic_fraction"]}, moment {row["moment"]}'),
        ("Source / role", f'{_cell(row["provenance_tag"] or None)} / {_cell(row["role"] or None)}'
                          f'{" / cyclic" if row["cyclic"] else ""}'),
    ]
    if row["filter_notes"]:
        kv.append(("Filter notes", row["filter_notes"]))
    kv.append(("Predicted (tool)", "; ".join(f'{c[5:]}: {_cell(row.get(c))}' for c in pred_cols)))
    kv.append(("Objectives (0-1, higher is better)", ", ".join(f'{k} {row["obj_" + k]}' for k in OBJECTIVES)))
    kv.append(("Heuristic gut-liability map", f'<code>{escape(row["liability_map"])}</code> '
                                              f'(score {row["liability_score"]}) <span class="mut">{escape(GUT_SENTENCE)}</span>'))
    kv.append(("Design-for-production score",
               f'{row["producibility"]} (length {row["prod_length"]}, cysteines {row["prod_cysteines"]}, '
               f'hydrophobicity {row["prod_hydrophobicity"]}, motifs {row["prod_motifs"]}, fusion {row["prod_fusion"]}); '
               f'about {_cell(row["litres_per_course"])} L culture per course under the assumed titre and dose'))
    kv.append(("Fate flag", f'{row["fate_category"]} (labile {row["fate_labile_hits"]}, protective '
                            f'{row["fate_protective_hits"]}, photo-sensitive residues {row["fate_photosensitive_residues"]}). '
                            f'<span class="mut">{escape(FATE_SENTENCE)}</span>'))
    checked = "checked against reference proteome" if row["detect_uniqueness_checked"] else "uniqueness NOT checked"
    kv.append(("Candidate signature fragments",
               f'{escape(row["detect_fragments"] or "none")} ({checked}); unique: '
               f'{escape(_cell(row["detect_unique_fragments"]))}. <span class="mut">{escape(DETECT_SENTENCE)}</span>'))
    # Values are already escaped above where they carry user text; keys are fixed strings.
    parts.append('<dl class="kv">' + "".join(f"<dt>{escape(k)}</dt><dd>{v if k in _RAW else escape(v)}</dd>" for k, v in kv) + "</dl>")
    parts.append("</details>")
    return "".join(parts)


_RAW = {"Heuristic gut-liability map", "Fate flag", "Candidate signature fragments"}


def render_html(result: ScreenResult, figures: Optional[Dict[str, str]] = None, title: str = "PepScout screening report",
                max_cards: int = 200, max_table_rows: int = 1000) -> str:
    cfg, prov = result.cfg, result.provenance
    tools = "; ".join(
        f'{p["target"]}: {p["tool"]} v{p["version"]} ({"available" if p["available"] else "UNAVAILABLE: " + p["reason"]})'
        for p in result.predictor_info
    ) or "none"
    notes = [str(i) for i in result.issues] + result.notes
    parts = [
        '<!doctype html><html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        f"<title>{escape(title)}</title><style>{_CSS}</style></head><body>",
        f"<h1>{escape(title)}</h1>",
        f'<p class="mut">Panel: {escape(cfg["panel"])} · PepScout {escape(prov["pepscout_version"])} · '
        f'config {prov["config_hash"][:10]} · input {(prov["input_sha256"] or "n/a")[:10]} · seed {prov["seed"]}</p>',
        f'<div class="banner"><strong>Predicted, not measured.</strong> {escape(DISCLAIMER)}</div>',
        f"<p>{escape(SAFETY_PROXY_SENTENCE)}</p>",
        f'<p class="mut">Tools: {escape(tools)}</p>',
    ]
    unconfirmed = prov["unconfirmed_proposals"]
    if unconfirmed:
        parts.append(
            '<div class="banner"><strong>Unconfirmed scientific settings (proposals):</strong> '
            + escape(", ".join(unconfirmed)) + ". The science lead has not signed these off.</div>"
        )
    if notes:
        parts.append("<h2>Notes and warnings</h2><ul>" + "".join(f"<li>{escape(n)}</li>" for n in notes) + "</ul>")
    parts.append(f"<h2>Summary ({len(result.rows)} peptides, {len(result.shortlist)} on the diverse shortlist)</h2>")
    if len(result.rows) > max_table_rows:
        parts.append(f'<p class="mut">Showing the top {max_table_rows} of {len(result.rows)} by rank; the CSV has every row.</p>')
    parts.append(_table(result.rows[:max_table_rows], _SUMMARY_COLS))
    if figures:
        parts.append("<h2>Figures</h2>")
        for name, svg in figures.items():
            parts.append(f"<figure><figcaption class=\"mut\">{escape(name)}</figcaption>{svg}</figure>")
    parts.append("<h2>Peptide cards</h2>")
    if len(result.rows) > max_cards:
        parts.append(f'<p class="mut">Cards are shown for the top {max_cards} of {len(result.rows)} peptides by rank.</p>')
    parts += [_card(r, result) for r in result.rows[:max_cards]]
    parts.append("<h2>Weights, config and provenance</h2>")
    parts.append("<pre>" + escape(json.dumps({"weights_used": result.weights_used,
                                              "provenance": {k: v for k, v in prov.items() if k != "timestamp_utc"}},
                                             indent=2, sort_keys=True)) + "</pre>")
    parts.append(f'<div class="banner">{escape(DISCLAIMER)}</div></body></html>')
    return "".join(parts)


def write_html(result: ScreenResult, path, figures: Optional[Dict[str, str]] = None, title: str = "PepScout screening report") -> None:
    Path(path).write_text(render_html(result, figures, title), encoding="utf-8", newline="\n")
