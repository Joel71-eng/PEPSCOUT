"""Dependency-free SVG plots (small files, work offline and in any browser)."""
from __future__ import annotations

from html import escape
from typing import Dict, List, Sequence, Tuple

# Colour-blind-safe palette (Okabe-Ito).
PALETTE = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#555555"]
W, H = 560, 400
ML, MR, MT, MB = 62, 20, 36, 52


def _frame(title: str, xlabel: str, ylabel: str, xmax: float = 1.0, ymax: float = 1.0) -> List[str]:
    pw, ph = W - ML - MR, H - MT - MB
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" '
        f'role="img" aria-label="{escape(title)}" font-family="sans-serif" font-size="12">',
        f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
        f'<text x="{W / 2}" y="22" text-anchor="middle" font-size="14" font-weight="bold" fill="#222">{escape(title)}</text>',
    ]
    for t in range(0, 6):
        v = t / 5
        x, y = ML + v * pw, MT + ph - v * ph
        out.append(f'<line x1="{ML}" y1="{y:.1f}" x2="{ML + pw}" y2="{y:.1f}" stroke="#e5e5e5"/>')
        out.append(f'<line x1="{x:.1f}" y1="{MT}" x2="{x:.1f}" y2="{MT + ph}" stroke="#e5e5e5"/>')
        out.append(f'<text x="{ML - 6}" y="{y + 4:.1f}" text-anchor="end" fill="#444">{v * ymax:.1f}</text>')
        out.append(f'<text x="{x:.1f}" y="{MT + ph + 16}" text-anchor="middle" fill="#444">{v * xmax:.1f}</text>')
    out.append(f'<rect x="{ML}" y="{MT}" width="{pw}" height="{ph}" fill="none" stroke="#888"/>')
    out.append(f'<text x="{ML + pw / 2}" y="{H - 10}" text-anchor="middle" fill="#222">{escape(xlabel)}</text>')
    out.append(
        f'<text transform="translate(16 {MT + ph / 2}) rotate(-90)" text-anchor="middle" fill="#222">{escape(ylabel)}</text>'
    )
    return out


def _legend(names: Sequence[str]) -> List[str]:
    out = []
    for n, name in enumerate(names):
        y = MT + 14 + 16 * n
        out.append(f'<rect x="{ML + 10}" y="{y - 9}" width="10" height="10" fill="{PALETTE[n % len(PALETTE)]}"/>')
        out.append(f'<text x="{ML + 26}" y="{y}" fill="#222">{escape(name)}</text>')
    return out


def lines_svg(curves: Dict[str, List[Tuple[float, float]]], title: str, xlabel: str, ylabel: str,
              xmax: float = 1.0, diagonal: bool = False) -> str:
    """Line chart with y in [0, 1] and x in [0, xmax]."""
    pw, ph = W - ML - MR, H - MT - MB
    out = _frame(title, xlabel, ylabel, xmax=xmax)
    if diagonal:
        out.append(f'<line x1="{ML}" y1="{MT + ph}" x2="{ML + pw}" y2="{MT}" stroke="#999" stroke-dasharray="4 4"/>')
    for n, (name, pts) in enumerate(sorted(curves.items())):
        d = " ".join(f"{ML + (x / xmax) * pw:.1f},{MT + ph - y * ph:.1f}" for x, y in pts)
        out.append(f'<polyline points="{d}" fill="none" stroke="{PALETTE[n % len(PALETTE)]}" stroke-width="2"/>')
    out += _legend(sorted(curves))
    out.append("</svg>")
    return "\n".join(out)


def roc_svg(curves: Dict[str, List[Tuple[float, float]]], title: str = "ROC curve (held-out set)") -> str:
    return lines_svg(curves, title, "False positive rate", "True positive rate", diagonal=True)


def scatter_svg(groups: Dict[str, List[Tuple[float, float, str]]], title: str, xlabel: str, ylabel: str) -> str:
    """groups: {group name: [(x, y, label)]} with x and y in [0, 1]."""
    pw, ph = W - ML - MR, H - MT - MB
    out = _frame(title, xlabel, ylabel)
    for n, (name, pts) in enumerate(sorted(groups.items())):
        color = PALETTE[n % len(PALETTE)]
        for x, y, label in pts:
            cx, cy = ML + x * pw, MT + ph - y * ph
            out.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5" fill="{color}" fill-opacity="0.8" stroke="#fff">'
                f"<title>{escape(label)}</title></circle>"
            )
    out += _legend(sorted(groups))
    out.append("</svg>")
    return "\n".join(out)
