"""Explanatory charts built from screening results (dependency-free SVG).

Every chart is a plain SVG string: it works offline, embeds in the HTML report and
in the web app, and shows a hover tooltip (<title>) with the underlying numbers.
Charts only *display* predicted or heuristic values; none of them re-score anything.
"""
from __future__ import annotations

import math
from html import escape
from typing import Dict, Iterable, List, Mapping, Optional, Sequence

PALETTE = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#555555"]
INK, MUTED, GRID = "#1f2933", "#52606d", "#e4e7eb"
FONT = 'font-family="Inter, Segoe UI, Arial, sans-serif"'

OBJECTIVES = ["activity", "safety", "producibility", "gut_liability", "fate", "detectability"]
OBJ_LABEL = {
    "activity": "Predicted activity", "safety": "Predicted safety", "producibility": "Producibility",
    "gut_liability": "Gut survival", "fate": "Environmental fate", "detectability": "Detectability",
}
# Residue classes used by the helical wheel.
HYDROPHOBIC = set("AVILMFWC")
CATIONIC = set("KRH")
ANIONIC = set("DE")


def _svg(w: int, h: int, title: str, body: Iterable[str], max_width: Optional[int] = None) -> str:
    style = f' style="max-width:{max_width}px"' if max_width else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="100%"{style} role="img" '
        f'aria-label="{escape(title)}" {FONT} font-size="15">'
        f'<rect width="{w}" height="{h}" fill="#ffffff" rx="10"/>'
        f'<text x="{w / 2}" y="28" text-anchor="middle" font-size="19" font-weight="700" fill="{INK}">{escape(title)}</text>'
        + "".join(body) + "</svg>"
    )


def empty_svg(message: str) -> str:
    return _svg(560, 120, "No data", [f'<text x="280" y="70" text-anchor="middle" fill="{MUTED}">{escape(message)}</text>'])


def _num(v) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and not math.isnan(float(v)) else None


# ---------------------------------------------------------------- ranked results
def score_breakdown_svg(rows: Sequence[Mapping], weights: Mapping[str, float], top: int = 12) -> str:
    """Stacked horizontal bars: how much each objective contributes to the weighted score."""
    rows = [r for r in rows if _num(r.get("weighted_score")) is not None][:top]
    if not rows:
        return empty_svg("Nothing to rank yet")
    scored = [o for o in OBJECTIVES if weights.get(o, 0) > 0]   # fate (unscored) and NA detectability are skipped
    total_w = sum(weights.get(o, 0) for o in scored) or 1.0
    ml, mr, bar_h, gap, top_pad = 200, 30, 24, 10, 70
    w, h = 800, top_pad + len(rows) * (bar_h + gap) + 96
    pw = w - ml - mr
    out = []
    for t in range(0, 6):
        x = ml + pw * t / 5
        out.append(f'<line x1="{x:.1f}" y1="{top_pad - 8}" x2="{x:.1f}" y2="{h - 88}" stroke="{GRID}"/>')
        out.append(f'<text x="{x:.1f}" y="{h - 70}" text-anchor="middle" fill="{MUTED}">{t / 5:.1f}</text>')
    for n, r in enumerate(rows):
        y = top_pad + n * (bar_h + gap)
        label = str(r.get("id", ""))[:18]
        out.append(f'<text x="{ml - 10}" y="{y + bar_h / 2 + 5}" text-anchor="end" fill="{INK}">{n + 1}. {escape(label)}</text>')
        x = ml
        for k, obj in enumerate(OBJECTIVES):
            if obj not in scored:
                continue
            val = _num(r.get(f"obj_{obj}")) or 0.0
            part = weights.get(obj, 0) / total_w * val
            seg = part * pw
            if seg > 0:
                out.append(
                    f'<rect x="{x:.1f}" y="{y}" width="{seg:.1f}" height="{bar_h}" fill="{PALETTE[k]}">'
                    f"<title>{escape(str(r.get('id')))}: {OBJ_LABEL[obj]} contributes {part:.3f} "
                    f"(value {val:.2f} x weight {weights.get(obj, 0) / total_w:.2f})</title></rect>"
                )
            x += seg
    for k, obj in enumerate(o for o in OBJECTIVES if o in scored):
        lx = 40 + (k % 3) * 235
        ly = h - 34 + (k // 3) * 22
        out.append(f'<rect x="{lx}" y="{ly - 11}" width="12" height="12" fill="{PALETTE[k]}"/>')
        out.append(f'<text x="{lx + 18}" y="{ly}" fill="{INK}" font-size="14">{OBJ_LABEL[obj]}</text>')
    return _svg(w, h, "Why each peptide ranks where it does (weighted score)", out)


def radar_svg(row: Mapping, title: Optional[str] = None) -> str:
    """Radar of the scored objectives for one peptide (all axes 0-1, higher is better; NA axes are left out)."""
    axes = [o for o in OBJECTIVES if _num(row.get(f"obj_{o}")) is not None]
    vals = [_num(row.get(f"obj_{o}")) for o in axes]
    cx, cy, rad = 300, 215, 130
    n = len(axes)

    def pt(i, f):
        a = -math.pi / 2 + 2 * math.pi * i / n
        return cx + rad * f * math.cos(a), cy + rad * f * math.sin(a)

    out = []
    for ring in (0.25, 0.5, 0.75, 1.0):
        pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in (pt(i, ring) for i in range(n)))
        out.append(f'<polygon points="{pts}" fill="none" stroke="{GRID}"/>')
    for i, o in enumerate(axes):
        x, y = pt(i, 1.0)
        out.append(f'<line x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" stroke="{GRID}"/>')
        lx, ly = pt(i, 1.2)
        anchor = "middle" if abs(lx - cx) < 10 else ("start" if lx > cx else "end")
        out.append(f'<text x="{lx:.1f}" y="{ly + 5:.1f}" text-anchor="{anchor}" fill="{INK}">{OBJ_LABEL[o]}</text>')
    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in (pt(i, v) for i, v in enumerate(vals)))
    out.append(f'<polygon points="{poly}" fill="{PALETTE[0]}" fill-opacity="0.25" stroke="{PALETTE[0]}" stroke-width="2.5"/>')
    for i, v in enumerate(vals):
        x, y = pt(i, v)
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{PALETTE[0]}"><title>{OBJ_LABEL[axes[i]]}: {v:.2f}</title></circle>')
    return _svg(600, 430, title or f"Objective profile: {row.get('id', '')}", out)


def property_scatter_svg(rows: Sequence[Mapping], xcol: str = "charge", ycol: str = "hydrophobic_fraction",
                         xlabel: str = "Net charge at pH 7", ylabel: str = "Hydrophobic fraction",
                         max_points: int = 4000, title: Optional[str] = None) -> str:
    """Property space of the whole set; shortlist and Pareto peptides are highlighted."""
    pts = [(r, _num(r.get(xcol)), _num(r.get(ycol))) for r in rows]
    pts = [(r, x, y) for r, x, y in pts if x is not None and y is not None]
    if not pts:
        return empty_svg("No numeric data to plot")
    step = max(1, len(pts) // max_points)  # deterministic thinning for huge sets
    shown = pts[::step]
    keep = {id(p[0]) for p in shown} | {id(r) for r, _, _ in pts if r.get("shortlist")}
    shown = [p for p in pts if id(p[0]) in keep]
    xs, ys = [p[1] for p in shown], [p[2] for p in shown]
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    px, py = (x1 - x0) * 0.05 or 0.5, (y1 - y0) * 0.05 or 0.05
    x0, x1, y0, y1 = x0 - px, x1 + px, y0 - py, y1 + py
    w, h, ml, mr, mt, mb = 700, 500, 76, 24, 84, 70
    pw, ph = w - ml - mr, h - mt - mb
    out = []
    for t in range(6):
        gx, gy = ml + pw * t / 5, mt + ph - ph * t / 5
        out.append(f'<line x1="{ml}" y1="{gy:.1f}" x2="{ml + pw}" y2="{gy:.1f}" stroke="{GRID}"/>')
        out.append(f'<line x1="{gx:.1f}" y1="{mt}" x2="{gx:.1f}" y2="{mt + ph}" stroke="{GRID}"/>')
        out.append(f'<text x="{ml - 8}" y="{gy + 5:.1f}" text-anchor="end" fill="{MUTED}">{y0 + (y1 - y0) * t / 5:.2f}</text>')
        out.append(f'<text x="{gx:.1f}" y="{mt + ph + 20}" text-anchor="middle" fill="{MUTED}">{x0 + (x1 - x0) * t / 5:.1f}</text>')
    out.append(f'<text x="{ml + pw / 2}" y="{h - 14}" text-anchor="middle" fill="{INK}">{escape(xlabel)}</text>')
    out.append(f'<text transform="translate(20 {mt + ph / 2}) rotate(-90)" text-anchor="middle" fill="{INK}">{escape(ylabel)}</text>')

    def cls(r):
        return 2 if r.get("shortlist") else 1 if r.get("pareto") else 0

    style = [("#9aa5b1", 3.5, 0.45, "Screened"), (PALETTE[0], 5, 0.8, "Pareto front"), (PALETTE[1], 8, 0.95, "Shortlist")]
    for level in (0, 1, 2):
        col, rr, op, _ = style[level]
        for r, x, y in shown:
            if cls(r) != level:
                continue
            cx, cy = ml + (x - x0) / (x1 - x0) * pw, mt + ph - (y - y0) / (y1 - y0) * ph
            tip = f"{r.get('id')}: {xlabel} {x:.2f}, {ylabel} {y:.2f}, rank {r.get('rank')}"
            out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{rr}" fill="{col}" fill-opacity="{op}" stroke="#fff">'
                       f"<title>{escape(tip)}</title></circle>")
    lx = ml + 14
    for col, rr, op, name in style:
        out.append(f'<circle cx="{lx}" cy="{mt - 16}" r="{rr}" fill="{col}" fill-opacity="{op}"/>')
        out.append(f'<text x="{lx + 14}" y="{mt - 11}" fill="{INK}">{name}</text>')
        lx += 30 + 8.5 * len(name)
    note = f" (every {step}th peptide drawn plus all shortlisted)" if step > 1 else ""
    return _svg(w, h, title or ("Property space of the screened set" + note), out)


def histogram_svg(values: Sequence[float], title: str, xlabel: str, bins: int = 20,
                  marker: Optional[float] = None, marker_label: str = "") -> str:
    vals = [v for v in (_num(x) for x in values) if v is not None]
    if not vals:
        return empty_svg("No numeric data to plot")
    lo, hi = min(vals), max(vals)
    if lo == hi:
        lo, hi = lo - 0.5, hi + 0.5
    counts = [0] * bins
    for v in vals:
        counts[min(bins - 1, int((v - lo) / (hi - lo) * bins))] += 1
    cmax = max(counts)
    w, h, ml, mr, mt, mb = 700, 420, 70, 24, 52, 68
    pw, ph = w - ml - mr, h - mt - mb
    out = []
    for t in range(5):
        gy = mt + ph - ph * t / 4
        out.append(f'<line x1="{ml}" y1="{gy:.1f}" x2="{ml + pw}" y2="{gy:.1f}" stroke="{GRID}"/>')
        out.append(f'<text x="{ml - 8}" y="{gy + 5:.1f}" text-anchor="end" fill="{MUTED}">{cmax * t / 4:.0f}</text>')
    bw = pw / bins
    for i, c in enumerate(counts):
        bh = ph * c / cmax if cmax else 0
        a, b = lo + (hi - lo) * i / bins, lo + (hi - lo) * (i + 1) / bins
        out.append(f'<rect x="{ml + i * bw + 1:.1f}" y="{mt + ph - bh:.1f}" width="{bw - 2:.1f}" height="{bh:.1f}" '
                   f'fill="{PALETTE[0]}"><title>{a:.2f} to {b:.2f}: {c} peptide(s)</title></rect>')
    for t in range(6):
        out.append(f'<text x="{ml + pw * t / 5:.1f}" y="{mt + ph + 20}" text-anchor="middle" fill="{MUTED}">{lo + (hi - lo) * t / 5:.2f}</text>')
    if marker is not None and lo <= marker <= hi:
        mx = ml + (marker - lo) / (hi - lo) * pw
        out.append(f'<line x1="{mx:.1f}" y1="{mt}" x2="{mx:.1f}" y2="{mt + ph}" stroke="{PALETTE[1]}" stroke-width="2.5" stroke-dasharray="6 4"/>')
        out.append(f'<text x="{mx + 6:.1f}" y="{mt + 16}" fill="{PALETTE[1]}" font-weight="700">{escape(marker_label)}</text>')
    out.append(f'<text x="{ml + pw / 2}" y="{h - 14}" text-anchor="middle" fill="{INK}">{escape(xlabel)}</text>')
    out.append(f'<text transform="translate(20 {mt + ph / 2}) rotate(-90)" text-anchor="middle" fill="{INK}">Number of peptides</text>')
    return _svg(w, h, title, out)


def bar_counts_svg(counts: Mapping[str, int], title: str, ylabel: str = "Count") -> str:
    """Simple labelled vertical bars (class balance, organisms, fate categories)."""
    items = [(k, v) for k, v in counts.items() if v is not None]
    if not items:
        return empty_svg("No data")
    cmax = max(v for _, v in items) or 1
    w, h, ml, mr, mt, mb = 700, 400, 70, 24, 52, 90
    pw, ph = w - ml - mr, h - mt - mb
    bw = pw / len(items)
    out = []
    for t in range(5):
        gy = mt + ph - ph * t / 4
        out.append(f'<line x1="{ml}" y1="{gy:.1f}" x2="{ml + pw}" y2="{gy:.1f}" stroke="{GRID}"/>')
        out.append(f'<text x="{ml - 8}" y="{gy + 5:.1f}" text-anchor="end" fill="{MUTED}">{cmax * t / 4:.0f}</text>')
    for i, (k, v) in enumerate(items):
        bh = ph * v / cmax
        x = ml + i * bw
        out.append(f'<rect x="{x + bw / 2 - min(bw - 12, 90) / 2:.1f}" y="{mt + ph - bh:.1f}" width="{min(bw - 12, 90):.1f}" height="{bh:.1f}" fill="{PALETTE[i % len(PALETTE)]}">'
                   f"<title>{escape(str(k))}: {v}</title></rect>")
        out.append(f'<text x="{x + bw / 2:.1f}" y="{mt + ph - bh - 6:.1f}" text-anchor="middle" fill="{INK}" font-weight="700">{v}</text>')
        out.append(f'<text x="{x + bw / 2:.1f}" y="{mt + ph + 20}" text-anchor="middle" fill="{INK}">{escape(str(k)[:16])}</text>')
    out.append(f'<text transform="translate(20 {mt + ph / 2}) rotate(-90)" text-anchor="middle" fill="{INK}">{escape(ylabel)}</text>')
    return _svg(w, h, title, out)


# ---------------------------------------------------------------- single peptide
def liability_strip_svg(sequence: str, liability_map: str, title: str = "Protease liability map") -> str:
    """One cell per residue; coloured where a liability pattern marks the residue."""
    n = len(sequence)
    if not n:
        return empty_svg("No sequence")
    cell = min(30, 660 // n)
    w = max(300, cell * n + 40)
    out = []
    for i, aa in enumerate(sequence):
        flag = i < len(liability_map) and liability_map[i] not in ".· "
        x = 20 + i * cell
        out.append(f'<rect x="{x}" y="60" width="{cell - 2}" height="{cell + 4}" rx="4" '
                   f'fill="{PALETTE[1] if flag else "#eef2f6"}"><title>position {i + 1} {aa}: '
                   f'{"liability marker " + liability_map[i] if flag else "no liability marker"}</title></rect>')
        out.append(f'<text x="{x + (cell - 2) / 2}" y="{60 + cell / 2 + 7}" text-anchor="middle" '
                   f'fill="{"#fff" if flag else INK}" font-weight="700">{escape(aa)}</text>')
    out.append(f'<text x="20" y="{60 + cell + 36}" fill="{MUTED}" font-size="13">Orange = residue flagged by a protease/chemical liability rule; hover for details.</text>')
    return _svg(w, 60 + cell + 56, title, out, max_width=w)


def helical_wheel_svg(sequence: str, title: str = "Helical wheel (100 degrees per residue)") -> str:
    """Looking down an alpha helix: amphipathic peptides show a hydrophobic and a cationic face."""
    shown_all = len(sequence)
    sequence = sequence[:18]  # the classic wheel shows five turns; longer peptides are cut here
    n = len(sequence)
    if not n:
        return empty_svg("No sequence")
    cx, cy, rad = 300, 235, 150
    pos = []
    mx = my = 0.0
    for i, aa in enumerate(sequence):
        a = math.radians(i * 100 - 90)
        pos.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
        if aa in HYDROPHOBIC:
            mx += math.cos(a)
            my += math.sin(a)
    out = [f'<circle cx="{cx}" cy="{cy}" r="{rad}" fill="none" stroke="{GRID}" stroke-dasharray="4 5"/>']
    for (x0, y0), (x1, y1) in zip(pos, pos[1:]):
        out.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="#dfe3e8"/>')
    norm = math.hypot(mx, my)
    if norm > 1e-9:
        k = min(1.0, norm / max(1, n / 3)) * (rad - 28)
        out.append(f'<line x1="{cx}" y1="{cy}" x2="{cx + mx / norm * k:.1f}" y2="{cy + my / norm * k:.1f}" '
                   f'stroke="{PALETTE[1]}" stroke-width="4" stroke-linecap="round"><title>direction of the hydrophobic face</title></line>')
    for i, (aa, (x, y)) in enumerate(zip(sequence, pos)):
        col = PALETTE[1] if aa in HYDROPHOBIC else PALETTE[0] if aa in CATIONIC else "#c0392b" if aa in ANIONIC else "#9aa5b1"
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="17" fill="{col}" stroke="#fff" stroke-width="2"><title>position {i + 1}: {aa}</title></circle>')
        out.append(f'<text x="{x:.1f}" y="{y + 5:.1f}" text-anchor="middle" fill="#fff" font-weight="700">{escape(aa)}</text>')
    cut = f"first 18 of {shown_all} residues; " if shown_all > 18 else ""
    out.append(f'<text x="{cx}" y="{cy - rad - 30}" text-anchor="middle" fill="{MUTED}" font-size="13">{cut}residue 1 at the top, turning clockwise</text>')
    lx = 40
    for col, name in ((PALETTE[1], "hydrophobic"), (PALETTE[0], "cationic (K R H)"), ("#c0392b", "anionic (D E)"), ("#9aa5b1", "polar / other")):
        out.append(f'<circle cx="{lx}" cy="438" r="7" fill="{col}"/><text x="{lx + 12}" y="443" fill="{INK}" font-size="13">{name}</text>')
        lx += 34 + 7 * len(name)
    out.append(f'<text x="20" y="470" fill="{MUTED}" font-size="12">A helical view is a heuristic: it assumes an alpha helix, which not every peptide forms.</text>')
    return _svg(600, 485, title, out)


def peptide_figures(row: Mapping) -> Dict[str, str]:
    """All single-peptide charts for one result row."""
    seq = str(row.get("sequence", ""))
    return {
        "radar": radar_svg(row),
        "wheel": helical_wheel_svg(seq),
        "liability": liability_strip_svg(seq, str(row.get("liability_map") or "")),
    }


def result_figures(rows: Sequence[Mapping], weights: Mapping[str, float]) -> Dict[str, str]:
    """Set-level charts for a finished screen."""
    fate: Dict[str, int] = {}
    for r in rows:
        k = str(r.get("fate_category") or "n/a")
        fate[k] = fate.get(k, 0) + 1
    return {
        "breakdown": score_breakdown_svg(rows, weights),
        "space": property_scatter_svg(rows),
        "scores": histogram_svg([r.get("weighted_score") for r in rows], "Distribution of weighted scores", "Weighted score (0-1)"),
        "length": histogram_svg([r.get("length") for r in rows], "Peptide length", "Residues", bins=15),
        "charge": histogram_svg([r.get("charge") for r in rows], "Net charge at pH 7", "Charge", bins=15),
        "fate": bar_counts_svg(fate, "Environmental-fate categories", "Peptides"),
    }
