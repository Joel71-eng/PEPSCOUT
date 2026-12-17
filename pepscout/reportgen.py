"""The full HTML report: findings, plots with plain-language readings, the ranking, tool checks.

One self-contained file (inline CSS and SVG, no external requests) so it opens offline and can be
sent by WhatsApp. Every interpretation sentence is generated from the run's own numbers and is worded
as a prediction or a design flag, never as a result. Interpretations never recommend raising
haemolysis or toxicity; the safety objective is reported as-is.
"""
from __future__ import annotations

import json
from html import escape
from statistics import median
from typing import Dict, List, Mapping, Optional, Sequence

from . import charts, crosscheck
from .messages import DETECT_SENTENCE, DISCLAIMER, predicted_by, PANEL_NAMES, FATE_SENTENCE, GUT_SENTENCE, SAFETY_PROXY_SENTENCE
from .pipeline import OBJECTIVES, ScreenResult

PLAIN = charts.OBJ_LABEL
ICON = {  # small inline icons (24x24 line icons)
    "summary": '<path d="M4 5h16M4 12h16M4 19h10"/>',
    "data": '<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v12c0 1.7 3.1 3 7 3s7-1.3 7-3V6M5 12c0 1.7 3.1 3 7 3s7-1.3 7-3"/>',
    "method": '<circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="12" r="2.5"/><circle cx="6" cy="18" r="2.5"/><path d="M8 7l8 4M8 17l8-4"/>',
    "rank": '<path d="M7 20V10M12 20V4M17 20v-7"/>',
    "plots": '<path d="M4 20V4M4 20h16"/><path d="M8 15l4-5 3 3 4-6"/>',
    "cards": '<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M8 9h8M8 13h8M8 17h5"/>',
    "tools": '<path d="M14 6a4 4 0 105 5l-9 9-3-3 9-9a4 4 0 00-2-2z"/>',
    "warn": '<path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17v.5"/>',
}


def _icon(name: str) -> str:
    return (f'<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICON[name]}</svg>')


def _fmt(v, nd: int = 2) -> str:
    return "n/a" if v is None else (f"{v:.{nd}f}" if isinstance(v, float) else str(v))


def _norm_weights(weights: Mapping[str, float]) -> Dict[str, float]:
    s = sum(weights.get(o, 0) for o in OBJECTIVES) or 1.0
    return {o: weights.get(o, 0) / s for o in OBJECTIVES}


# ----------------------------------------------------------------- interpretation
def explain_candidate(row: Mapping, weights: Mapping[str, float]) -> str:
    """Why this peptide ranks where it does, from its own objective values (plain language)."""
    w = _norm_weights(weights)
    scored = [o for o in OBJECTIVES if w[o] > 0 and row.get(f"obj_{o}") is not None]
    vals = {o: float(row.get(f"obj_{o}") or 0.0) for o in scored}
    contrib = sorted(scored, key=lambda o: -(w[o] * vals[o]))
    weakest = min(scored, key=lambda o: vals[o])
    top = ", ".join(f"{PLAIN[o].lower()} ({vals[o]:.2f})" for o in contrib[:2])
    s = f"Its score is driven mainly by {top}. The weakest objective is {PLAIN[weakest].lower()} ({vals[weakest]:.2f})"
    if vals[weakest] < 0.4:
        s += ", which a lab team should weigh before choosing it"
    s += "."
    if not row.get("passes_filters"):
        s += f" It fails the panel property filters ({row.get('filter_notes')})."
    return s


def _activity_basis(result: ScreenResult) -> str:
    used = [p for p in result.predictor_info if p["target"] == "activity" and p["available"]]
    if not used:
        return "no activity predictor was available, so the activity objective is zero for every peptide"
    names = ", ".join(f'{p["tool"]} v{p["version"]}' for p in used)
    only_baseline = all(p["tool"] == "charge-baseline" for p in used)
    if only_baseline:
        return (f"the only activity predictor was {names}, which scores net charge and nothing else: treat the activity "
                "ranking as a rough charge screen, not as evidence of potency")
    return f"activity came from {names}"


def control_summary(result: ScreenResult) -> Optional[dict]:
    pos = [r for r in result.rows if r.get("role") == "positive_control" and r.get("rank")]
    neg = [r for r in result.rows if r.get("role") == "negative_control" and r.get("rank")]
    if not (pos or neg):
        return None
    n = max(1, len([r for r in result.rows if r.get("rank")]))
    out = {"n_ranked": n, "pos": pos, "neg": neg}
    if neg:
        out["neg_median_pct"] = round(100 * median(r["rank"] for r in neg) / n)
    if pos:
        out["pos_median_pct"] = round(100 * median(r["rank"] for r in pos) / n)
    return out


def _control_text(cs: Optional[dict]) -> str:
    if not cs:
        return ("No controls were included in this run. A trustworthy screen needs at least one known active (positive "
                "control) and a scrambled copy (negative control); add them with the roles <code>positive_control</code> "
                "and <code>negative_control</code>.")
    bits = []
    if cs.get("pos"):
        bits.append(f"{len(cs['pos'])} positive control(s) sit at a median position of the top {cs['pos_median_pct']}%")
    if cs.get("neg"):
        bits.append(f"{len(cs['neg'])} negative control(s) at the top {cs['neg_median_pct']}%")
    text = "; ".join(bits) + " of the ranked list."
    if cs.get("neg") and cs["neg_median_pct"] <= 50:
        text += (" <b>Warning:</b> scrambled sequences rank in the upper half, so the scoring does not separate real sequence "
                 "order from composition. This is expected when activity comes from charge alone; do not read the order of "
                 "the top candidates as evidence of potency.")
    elif cs.get("neg") and cs.get("pos") and cs["pos_median_pct"] < cs["neg_median_pct"]:
        text += " Known actives rank above scrambled copies, which is the direction a useful screen should show."
    return text


# ----------------------------------------------------------------- sections
def _tile(v, label) -> str:
    return f'<div class="tile"><b>{escape(str(v))}</b><span>{escape(label)}</span></div>'


def _bars(row: Mapping) -> str:
    cells = []
    for k, o in enumerate(OBJECTIVES):
        if row.get(f"obj_{o}") is None:
            continue   # NA objectives (fate unscored, detectability without a proteome) draw no bar
        v = float(row.get(f"obj_{o}") or 0)
        cells.append(f'<span class="mini" title="{escape(PLAIN[o])}: {v:.2f}"><i style="width:{v * 100:.0f}%;'
                     f'background:{charts.PALETTE[k]}"></i></span>')
    return '<span class="minis">' + "".join(cells) + "</span>"


def _ranking_table(rows: Sequence[Mapping], n: int) -> str:
    head = ("<tr><th>Rank</th><th>Peptide</th><th>Sequence</th><th>Score</th><th>Objectives</th>"
            "<th>Flags</th></tr>")
    body = []
    for r in rows[:n]:
        flags = [x for x, on in (("Pareto", r.get("pareto")), ("shortlist", r.get("shortlist")),
                                 ("fails filters", not r.get("passes_filters")),
                                 (str(r.get("role") or ""), r.get("role"))) if on]
        body.append(f"<tr><td>{r['rank']}</td><td>{escape(str(r['id']))}</td><td><code>{escape(r['sequence'])}</code></td>"
                    f"<td>{_fmt(r.get('weighted_score'), 3)}</td><td>{_bars(r)}</td><td>{escape(', '.join(flags))}</td></tr>")
    legend = "".join(f'<span><i style="background:{charts.PALETTE[k]}"></i>{escape(PLAIN[o])}</span>' for k, o in enumerate(OBJECTIVES))
    return (f'<div class="scroll"><table><thead>{head}</thead><tbody>{"".join(body)}</tbody></table></div>'
            f'<div class="legend">{legend}</div>')


def _controls_table(rows: Sequence[Mapping]) -> str:
    ctl = [r for r in rows if r.get("role") in ("positive_control", "negative_control")]
    if not ctl:
        return "<p class='mut'>No controls in this run.</p>"
    body = "".join(f"<tr><td>{escape(str(r['id']))}</td><td>{escape(str(r['role']))}</td><td>{_fmt(r.get('rank'))}</td>"
                   f"<td>{_fmt(r.get('weighted_score'), 3)}</td><td>{escape(str(r.get('provenance_tag') or ''))}</td></tr>"
                   for r in ctl[:40])
    return ("<div class='scroll'><table><thead><tr><th>Control</th><th>Role</th><th>Rank</th><th>Score</th><th>Where it came from"
            f"</th></tr></thead><tbody>{body}</tbody></table></div>")


def _cost_table(result: ScreenResult) -> str:
    """Litres of culture per treatment course for the headline candidate under every scenario (never one number)."""
    from .features import molecular_weight
    from .producibility import cost_scenarios
    head = next((r for r in result.rows if r.get("shortlist")), None) or next((r for r in result.rows if r.get("rank")), None)
    if not head:
        return ""
    cfg = result.cfg
    sc = cfg["cost_scenarios"]
    data = cost_scenarios(molecular_weight(head["sequence"]), cfg["fusion"]["carrier_mw_da"], sc["titre_g_per_l"],
                          sc["recovery"], sc["dose_mg_day"], sc["days"])
    doses = sc["dose_mg_day"]
    cells = {(d["titre_g_per_l"], d["recovery"], d["dose_mg_day"]): d["litres_per_course"] for d in data}
    th = "".join(f"<th>{d} mg/day</th>" for d in doses)
    body = "".join(
        f"<tr><td>{t} g/L</td><td>{int(r * 100)}%</td>"
        + "".join(f"<td>{cells[(t, r, d)]:,.1f} L</td>" for d in doses) + "</tr>"
        for t in sc["titre_g_per_l"] for r in sc["recovery"])
    return (f"<p>Culture volume for a {sc['days']}-day course of <b>{escape(str(head['id']))}</b> ({head['mass_da']} Da), fused to a "
            f"{cfg['fusion']['carrier_mw_da']:,} Da {escape(str(cfg['fusion'].get('carrier', 'carrier')))} carrier. Titre, recovery and "
            "dose are assumptions for illustration; 0.06 g/L is the order of magnitude reported for a thioredoxin-kalata B1 fusion "
            "in <i>E. coli</i>. Doses are not clinical doses.</p>"
            f"<div class='scroll'><table><thead><tr><th>Titre</th><th>Recovery</th>{th}</tr></thead><tbody>{body}</tbody></table></div>")


def _sensitivity_table(result: ScreenResult, n: int = 10) -> str:
    sets = result.sensitivity_sets
    if not sets:
        return ""
    head = "<tr><th>Peptide</th><th>Main weights</th>" + "".join(f"<th>{escape(s.replace('_', ' '))}</th>" for s in sets) + "<th>Range</th></tr>"
    body = []
    for r in [x for x in result.rows if x.get("rank")][:n]:
        ranks = [r.get(f"rank_{s}") for s in sets]
        allr = [r["rank"]] + [x for x in ranks if x]
        body.append(f"<tr><td>{escape(str(r['id']))}</td><td>{r['rank']}</td>"
                    + "".join(f"<td>{_fmt(x)}</td>" for x in ranks) + f"<td>{min(allr)} to {max(allr)}</td></tr>")
    return f'<div class="scroll"><table><thead>{head}</thead><tbody>{"".join(body)}</tbody></table></div>'


_EXPAND_JS = (
    "<script>document.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('.figbtn');if(!b)return;"
    "var s=b.parentNode.querySelector('svg');if(!s)return;var d=document.createElement('div');d.className='lb';"
    "d.innerHTML='<button>Close</button><div class=in></div>';d.querySelector('.in').appendChild(s.cloneNode(true));"
    "d.querySelector('button').onclick=function(){d.remove()};document.addEventListener('keydown',function k(ev){"
    "if(ev.key==='Escape'){d.remove();document.removeEventListener('keydown',k)}});document.body.appendChild(d)});</script>")


def _fig(svg: str, what: str, means: str, caution: str = "") -> str:
    c = f'<p class="caution"><b>Caution.</b> {caution}</p>' if caution else ""
    return (f'<figure class="fig"><div class="figbox"><button type="button" class="figbtn" data-fig="1">Expand</button>{svg}</div><figcaption><p><b>What it shows.</b> {what}</p>'
            f'<p><b>What it means.</b> {means}</p>{c}</figcaption></figure>')


def _plots_section(result: ScreenResult) -> str:
    rows = result.rows
    w = result.weights_used
    n = len(rows)
    in_window = sum(1 for r in rows if r.get("passes_filters"))
    sl = [r for r in rows if r.get("shortlist")]
    f = charts.result_figures(rows, w)
    out = []
    out.append(_fig(
        f["breakdown"],
        "For the top peptides, how much of the weighted score comes from each of the six objectives (bar length is the score, "
        "colour is the objective, widths follow the configured weights).",
        "Candidates with similar scores can win for different reasons. A peptide whose bar is mostly one colour is carried by "
        "one strength; a balanced bar is a more even compromise.",
        "The weights are proposals until the science lead confirms them; re-weighting changes the order (see the sensitivity table)."))
    out.append(_fig(
        f["space"],
        f"Every screened peptide placed by net charge (across) and hydrophobic fraction (up). Orange points are on the diverse "
        f"shortlist ({len(sl)}), blue are on the Pareto front, grey are the rest.",
        f"{in_window:,} of {n:,} peptides ({100 * in_window / max(n, 1):.0f}%) fall inside the panel's property window. Antimicrobial "
        "peptides are usually cationic with a moderate hydrophobic share; peptides far from that region are unlikely to behave "
        "like typical membrane-acting AMPs.",
        "Position in this plot is a computed property, not an activity measurement."))
    out.append(_fig(
        charts.property_scatter_svg(rows, "gut_score", "producibility", "Gut score (1 = fewer protease sites)",
                                    "Design-for-production score",
                                    title="Gut survival versus design for production"),
        "The trade-off between surviving gut proteases (across) and how suitable the sequence is for recombinant production (up).",
        "A peptide in the top right scores well on both. Cyclic peptides use an assumed gut multiplier (see the sensitivity table), "
        "so their position is the least certain.",
        f"Gut score is a crude protease-site count. {escape(GUT_SENTENCE)}"))
    out.append(_fig(
        f["scores"], "How the weighted scores are spread over the screened set.",
        "A narrow, high cluster means many peptides look alike to the scoring; a long tail means few stand out. "
        "Only the top of the list is of practical interest because only a handful can be tested in a lab.", ""))
    out.append(_fig(
        f["charge"], "Net charge at pH 7 across the set (a simple count: K and R +1, H +0.1, D and E -1).",
        "Positive charge is what draws a peptide to the negatively charged bacterial surface, so a set centred well below +3 is "
        "unlikely to contain many membrane-acting candidates.", "This is a crude charge rule; modlAMP's pH-dependent value is "
        "compared in the tool check section."))
    out.append(_fig(
        f["fate"], "How many peptides fall into each environmental-fate design category.",
        "Fate is not scored in this version: no cited rules are loaded, so every peptide reads 'not scored (no cited rules)'. "
        "Nothing is claimed about breakdown. Only the count of photosensitive residues is shown as information.",
        escape(FATE_SENTENCE)))
    return "".join(out)


def _cards(result: ScreenResult, n: int) -> str:
    rows = [r for r in result.rows if r.get("shortlist")] or [r for r in result.rows if r.get("rank")]
    out = []
    for r in rows[:n]:
        figs = charts.peptide_figures(r)
        frag = r.get("detect_unique_fragments") if r.get("detect_uniqueness_checked") else None
        facts = [("Length", r["length"]), ("Mass (Da)", r["mass_da"]), ("Net charge", r["charge"]),
                 ("Hydrophobic fraction", r["hydrophobic_fraction"]), ("Hydrophobic moment", r["moment"]),
                 ("Production score", r["producibility"]),
                 ("Culture per course (L, assumed)", _fmt(r.get("litres_per_course"))),
                 ("Fate flag", r["fate_category"]), ("Needs oxidative folding", "yes" if r.get("needs_oxidative_folding") else "no"),
                 ("Signature fragments", r.get("detect_fragments") or "none")]
        fx = "".join(f"<div><span>{escape(k)}</span><b>{escape(str(v))}</b></div>" for k, v in facts)
        preds = "; ".join(f"{c[5:]}: {_fmt(r.get(c), 3)}" for c in result.columns if c.startswith("pred_") and r.get(c) is not None)
        out.append(
            f'<article class="cand" id="c-{escape(str(r["id"]))}"><h3>#{r["rank"]} &nbsp;{escape(str(r["id"]))}'
            f'<small>score {_fmt(r.get("weighted_score"), 3)}</small></h3><code class="seq">{escape(r["sequence"])}</code>'
            f'<p>{escape(explain_candidate(r, result.weights_used))}</p><div class="facts">{fx}</div>'
            f'<p class="mut">Predicted by: {escape(preds or "no predictor values")}. Liability map '
            f'<code>{escape(r["liability_map"])}</code>. '
            f'{"Unique fragments: " + escape(str(frag)) if frag else "Fragment uniqueness not checked (no reference proteome)."}</p>'
            f'<div class="grid2"><div>{figs["radar"]}</div><div>{figs["wheel"]}</div></div>{figs["liability"]}</article>')
    return "".join(out) or "<p>No ranked peptides.</p>"


def _tools_section(result: ScreenResult) -> str:
    seqs = [r["sequence"] for r in result.rows]
    ref = crosscheck.modlamp_descriptors(seqs[:5000])
    agree = crosscheck.charge_mass_agreement(result.rows, ref) if ref else {}
    if agree:
        text = (f"modlAMP agrees with PepScout on mass for {agree['within_mass_tolerance']} of {agree['n']} peptides "
                f"(largest difference {agree['max_mass_diff_da']} Da) and on charge within {agree['charge_tolerance']} unit for "
                f"{agree['within_charge_tolerance']} of {agree['n']} (largest difference {agree['max_charge_diff']}). Charge differs "
                "by design: PepScout uses a simple residue count, modlAMP uses pKa values at pH 7 including the termini.")
        extra = ["<p class='mut'>Extra descriptors from modlAMP for the top candidates (not used in ranking):</p>",
                 "<div class='scroll'><table><thead><tr><th>Peptide</th><th>pI</th><th>Boman index</th><th>Instability</th>"
                 "<th>Aliphatic</th></tr></thead><tbody>"]
        for r in [x for x in result.rows if x.get("shortlist")][:10]:
            d = ref.get(r["sequence"])
            if d:
                extra.append(f"<tr><td>{escape(str(r['id']))}</td><td>{d['pi']:.2f}</td><td>{d['boman']:.2f}</td>"
                             f"<td>{d['instability']:.1f}</td><td>{d['aliphatic']:.1f}</td></tr>")
        extra.append("</tbody></table></div>")
        block = f"<p>{escape(text)}</p>" + "".join(extra)
    else:
        block = ("<p>modlAMP is not installed in this environment, so the independent charge and mass cross-check was skipped. "
                 "Install it with <code>pip install modlamp</code> to add it to the next report.</p>")
    rows = "".join(
        f"<tr><td>{escape(t['tool'])}</td><td>{escape(t['role'])}</td><td>{escape(t.get('version', '-'))}</td>"
        f"<td><span class='pill'>{escape(t['status'])}</span></td><td>{escape(t['detail'])}</td></tr>"
        for t in crosscheck.tool_status())
    used = "".join(
        f"<tr><td>{escape(p['target'])}</td><td>{escape(p['tool'])}</td><td>{escape(str(p['version']))}</td>"
        f"<td>{'available' if p['available'] else 'UNAVAILABLE: ' + escape(str(p.get('reason', '')))}</td></tr>"
        for p in result.predictor_info)
    return (block + "<h3>Predictors used in this run</h3><div class='scroll'><table><thead><tr><th>Target</th><th>Tool</th>"
            f"<th>Version</th><th>Status</th></tr></thead><tbody>{used}</tbody></table></div>"
            "<h3>All tools named in the manual</h3><div class='scroll'><table><thead><tr><th>Tool</th><th>Role</th><th>Version</th>"
            f"<th>Status</th><th>Detail</th></tr></thead><tbody>{rows}</tbody></table></div>")


def _summary(result: ScreenResult, context: Mapping) -> str:
    rows = result.rows
    c = result.provenance["counts"]
    ranked = [r for r in rows if r.get("rank")]
    sl = [r for r in rows if r.get("shortlist")]
    # headline candidate: best shortlisted peptide, never a control or a filter failure
    top = sl[0] if sl else next((r for r in ranked if r.get("role") != "negative_control"), None)
    cs = control_summary(result)
    tiles = "".join([
        _tile(f"{c['records_screened']:,}", "peptides screened"), _tile(f"{c['pass_filters']:,}", "pass property filters"),
        _tile(f"{c['pareto_front']:,}", "on the Pareto front"), _tile(f"{c['shortlist']:,}", "diverse shortlist"),
        _tile(_fmt(top.get("weighted_score"), 2) if top else "n/a", "top shortlisted score")])
    bullets = []
    if top:
        bullets.append(f"The best-ranked shortlisted candidate is <b>{escape(str(top['id']))}</b> (<code>{escape(top['sequence'])}</code>, "
                       f"score {_fmt(top.get('weighted_score'), 3)}). {escape(explain_candidate(top, result.weights_used))}")
    if sl:
        bullets.append(f"{len(sl)} candidates make the diverse shortlist (at most {result.cfg['ranking']['max_per_cluster']} per "
                       "similarity cluster), so the list is not a set of near-copies.")
    bullets.append(f"Basis of the activity score: {escape(_activity_basis(result))}.")
    bullets.append(_control_text(cs))
    n_unc = len(result.provenance["unconfirmed_proposals"])
    if n_unc:
        bullets.append(f"{n_unc} scientific settings are still proposals awaiting science-lead confirmation (listed under Methods).")
    if result.issues:
        bullets.append(f"{sum(1 for i in result.issues if i.level == 'error')} input records were rejected; they are listed at the end.")
    return (f'<div class="tiles">{tiles}</div><div class="callout"><b>Predicted, not measured.</b> {escape(DISCLAIMER)}</div>'
            f'<ul class="findings">{"".join(f"<li>{b}</li>" for b in bullets)}</ul>'
            f'<p><b>What a lab would consider first.</b> Take the top of the shortlist together with at least one positive control '
            f'and one scrambled negative control, and measure MIC and haemolysis under supervision and institutional approval. '
            f'The scores above only decide <i>which</i> candidates are worth that effort.</p>')


def _method(result: ScreenResult, context: Mapping) -> str:
    cfg, prov = result.cfg, result.provenance
    w = _norm_weights(result.weights_used)
    wt = "".join(f"<tr><td>{escape(PLAIN[o])}</td><td>{f'{w[o]:.2f}' if w[o] > 0 else 'not scored'}</td></tr>" for o in OBJECTIVES)
    unscored = [PLAIN[o] for o in OBJECTIVES if w[o] <= 0]
    na_note = ("<p class='mut'><b>Not scored in this run:</b> " + escape(", ".join(unscored)) + ". Fate has no cited rules yet "
               "(weight 0). Detectability is NA until a reference proteome is supplied. The remaining weights are renormalised, "
               "so the table above sums to 1.</p>") if unscored else ""
    filt = context.get("filters") or []
    fl = "".join(f"<tr><td>{escape(k)}</td><td>{escape(v)}</td></tr>" for k, v in filt)
    f = cfg["filters"]
    window = f"length {f.get('length')}, charge {f.get('charge')}, hydrophobic fraction {f.get('hydrophobic_fraction')}, forbidden residues {f.get('forbid_residues')}"
    unc = prov["unconfirmed_proposals"]
    src = context.get("source") or "pasted or uploaded peptides"
    cite = context.get("citation")
    return (
        f"<dl class='kv'><dt>Input</dt><dd>{escape(src)}</dd>"
        + (f"<dt>Retrieved</dt><dd>{escape(context['retrieval_date'])}</dd>" if context.get("retrieval_date") else "")
        + (f"<dt>Terms</dt><dd>{escape(context['terms'])}</dd>" if context.get("terms") else "")
        + (f"<dt>Cite</dt><dd>{escape(cite)}</dd>" if cite else "")
        + f"<dt>Panel</dt><dd>{escape(cfg['panel'])}</dd><dt>Property window</dt><dd>{escape(window)}</dd>"
        f"<dt>Seed</dt><dd>{prov['seed']}</dd><dt>Config hash</dt><dd><code>{prov['config_hash'][:16]}</code></dd>"
        f"<dt>Input hash</dt><dd><code>{(prov['input_sha256'] or 'n/a')[:16]}</code></dd>"
        f"<dt>PepScout</dt><dd>{escape(prov['pepscout_version'])}</dd></dl>"
        + ("<h3>Data selection rules applied</h3><div class='scroll'><table><tbody>" + fl + "</tbody></table></div>" if fl else "")
        + "<h3>How the ranking works</h3><ol><li>Each peptide gets up to six objectives in [0,1], higher is better: predicted activity, "
          "predicted safety (1 minus the worst harm score), production suitability, gut survival, environmental-fate design flag and "
          "detectability.</li><li>A weighted score combines them using the weights below; the Pareto front lists peptides no other "
          "peptide beats on every objective.</li><li>Look-alike peptides are clustered and the shortlist keeps at most a few per "
          "cluster.</li></ol>"
          f"<div class='scroll'><table><thead><tr><th>Objective</th><th>Weight</th></tr></thead><tbody>{wt}</tbody></table></div>"
          + na_note + f"<p class='mut'>{escape(SAFETY_PROXY_SENTENCE)}</p>"
          "<p class='mut'>Toxicity: not assessed (no predictor installed). A blank toxicity column is NOT a claim of safety. "
          "Weights, cut-offs and the cyclic gut multiplier are judgement calls [J], not literature standards.</p>"
        + (f"<h3>Settings awaiting science-lead confirmation</h3><p>{' '.join(f'<span class=pill>{escape(u)}</span>' for u in unc)}</p>" if unc else ""))


_CSS = """
:root{color-scheme:light dark;--bg:#f4f6f8;--card:#fff;--fg:#17212b;--mut:#5b6773;--line:#e1e6ea;--acc:#0b7285;--acc2:#e8590c;--warn:#fff4d6;--warnfg:#5c4400}
@media (prefers-color-scheme:dark){:root{--bg:#10161c;--card:#18212a;--fg:#e8edf2;--mut:#9aa7b3;--line:#2a3541;--acc:#3bc9db;--acc2:#ff922b;--warn:#3b3000;--warnfg:#ffe69c}}
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:70px}
body{margin:0;font:17px/1.6 system-ui,-apple-system,Segoe UI,sans-serif;background:var(--bg);color:var(--fg)}
header.top{background:linear-gradient(120deg,#0b7285,#1864ab);color:#fff;padding:28px 20px 22px}
header.top h1{margin:0;font-size:1.9rem}header.top p{margin:.3rem 0 0;opacity:.9;font-size:.95rem}
nav.toc{position:sticky;top:0;z-index:5;background:var(--card);border-bottom:1px solid var(--line);display:flex;gap:4px;overflow-x:auto;padding:6px 12px}
nav.toc a{display:flex;align-items:center;gap:6px;white-space:nowrap;padding:8px 12px;border-radius:999px;color:var(--fg);text-decoration:none;font-size:.92rem}
nav.toc a:hover{background:var(--line)}.ic{width:18px;height:18px;flex:none}
main{max-width:1100px;margin:0 auto;padding:8px 16px 48px}
section{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px 20px;margin:18px 0}
section>h2{display:flex;align-items:center;gap:10px;margin:0 0 10px;font-size:1.35rem;color:var(--acc)}
h3{margin:1.2rem 0 .4rem;font-size:1.05rem}code{font-family:ui-monospace,Consolas,monospace;font-size:.88em;overflow-wrap:anywhere}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:8px 0 14px}
.tile{background:var(--bg);border:1px solid var(--line);border-radius:12px;padding:12px 14px;display:flex;flex-direction:column}
.tile b{font-size:1.7rem;color:var(--acc)}.tile span{color:var(--mut);font-size:.85rem}
.callout{background:var(--warn);color:var(--warnfg);padding:12px 14px;border-radius:10px;margin:10px 0}
.findings li{margin:.4rem 0}.mut{color:var(--mut);font-size:.9rem}.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:.92rem}th,td{border-bottom:1px solid var(--line);padding:6px 9px;text-align:left;vertical-align:top}
th{background:var(--bg);position:sticky;top:0}.minis{display:inline-flex;gap:3px}.mini{display:inline-block;width:34px;height:10px;background:var(--line);border-radius:5px;overflow:hidden}
.mini i{display:block;height:100%}.legend{display:flex;flex-wrap:wrap;gap:12px;font-size:.82rem;color:var(--mut);margin:6px 0}
.legend i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px}
.fig{margin:18px 0;display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:18px;align-items:start}
.fig svg{width:100%;height:auto;border:1px solid var(--line);border-radius:10px}.fig figcaption p{margin:.2rem 0 .7rem;font-size:.96rem}
.figbox{position:relative;min-width:0;overflow-x:auto}.figbtn{position:absolute;top:6px;right:6px;z-index:1;border:1px solid var(--line);background:#fff;border-radius:999px;padding:4px 12px;font-size:.85rem;cursor:pointer}
.lb{position:fixed;inset:0;z-index:99;background:rgba(15,23,32,.92);overflow:auto;padding:16px}.lb .in{background:#fff;border-radius:10px;padding:10px;min-width:100%;width:max-content}.lb svg{width:100%;height:auto}
.lb button{position:sticky;top:0;float:right;margin:0 0 8px 8px;padding:8px 16px;border-radius:8px;border:0;background:#0b7285;color:#fff;font-size:1rem}
.caution{color:var(--mut)}@media(max-width:800px){.fig{grid-template-columns:1fr}}
.cand{border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin:14px 0;background:var(--bg)}
.cand h3{margin:0 0 4px;display:flex;justify-content:space-between;gap:10px}.cand h3 small{color:var(--mut);font-weight:400}
.seq{display:block;background:var(--card);padding:8px;border-radius:8px;border:1px solid var(--line)}
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:6px 12px;margin:10px 0}
.facts div{display:flex;flex-direction:column;font-size:.88rem}.facts span{color:var(--mut)}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:10px}@media(max-width:700px){.grid2{grid-template-columns:1fr}}
.pill{background:var(--bg);border:1px solid var(--line);border-radius:999px;padding:1px 9px;font-size:.8rem;white-space:nowrap}
.kv{display:grid;grid-template-columns:max-content 1fr;gap:4px 16px}.kv dt{color:var(--mut)}.kv dd{margin:0;overflow-wrap:anywhere}
footer{max-width:1100px;margin:0 auto;padding:0 16px 40px;color:var(--mut);font-size:.9rem}
@media print{nav.toc{display:none}body{background:#fff;font-size:12px}section{break-inside:avoid-page;border:none}header.top{background:#0b7285!important;-webkit-print-color-adjust:exact}}
"""


def render_report(result: ScreenResult, context: Optional[Mapping] = None, generated: Optional[str] = None,
                  top_n: int = 15, max_cards: int = 10, title: str = "PepScout screening report") -> str:
    """The complete HTML report as one string. ``generated`` (a date string) is shown only if given."""
    context = context or {}
    rows = result.rows
    ranked = [r for r in rows if r.get("rank")]
    sections = [
        ("summary", "Summary", _summary(result, context)),
        ("data", "Data and methods", _method(result, context)),
        ("ranking", "Candidate ranking",
         f"<p>The top {min(top_n, len(ranked))} of {len(ranked):,} ranked peptides. Bars show the six objectives "
         "(hover for values). The full table is in the CSV.</p>" + _ranking_table(ranked, top_n)
         + "<h3>Does the order depend on the weights?</h3><p>Each column re-ranks the same peptides under a different weight set. "
           "A narrow range means the candidate is a robust pick; a wide range means its rank depends on what you value most.</p>"
         + _sensitivity_table(result)
         + "<h3>Controls (shown separately)</h3>" + _controls_table(rows)
         + "<h3>Production cost scenarios (assumptions, not predictions of price)</h3>" + _cost_table(result)),
        ("plots", "Findings in plots", _plots_section(result)),
        ("candidates", "Candidate cards",
         "<p>Per-candidate profile: objective radar, helical wheel (assumes an alpha-helix) and the protease-liability strip.</p>"
         + _cards(result, max_cards)),
        ("tools", "Tool checks and integration", _tools_section(result)),
        ("limits", "Limits and responsible use",
         "<ul><li>Every number here is a prediction or a heuristic design flag. None is an experimental result.</li>"
         "<li>Published activity predictors are biased towards E. coli and a few strains; Klebsiella performance must be "
         "checked on held-out data (use the benchmark).</li>"
         f"<li>{escape(GUT_SENTENCE)}</li><li>{escape(FATE_SENTENCE)}</li><li>{escape(DETECT_SENTENCE)}</li>"
         "<li>PepScout has no mode that optimises toxicity or haemolysis upward; haemolysis and toxicity are mandatory columns "
         "(shown as NA when no predictor is available).</li>"
         "<li>Only peptide sequences are processed; nothing is stored. Wet-lab work needs supervision and institutional approval.</li>"
         "</ul>"
         + (f"<h3>Input problems</h3><ul>{''.join(f'<li>{escape(str(i))}</li>' for i in result.issues[:50])}</ul>" if result.issues else "")
         + (f"<h3>Run notes</h3><ul>{''.join(f'<li>{escape(n)}</li>' for n in result.notes)}</ul>" if result.notes else "")
         + "<h3>Reproduce this run</h3><pre>"
         + escape(json.dumps({k: v for k, v in result.provenance.items() if k != "timestamp_utc"}, indent=2, sort_keys=True))
         + "</pre>"),
    ]
    icons = {"summary": "summary", "data": "data", "ranking": "rank", "plots": "plots", "candidates": "cards", "tools": "tools",
             "limits": "warn"}
    nav = "".join(f'<a href="#{k}">{_icon(icons[k])}{escape(t)}</a>' for k, t, _ in sections)
    body = "".join(f'<section id="{k}"><h2>{_icon(icons[k])}{escape(t)}</h2>{html}</section>' for k, t, html in sections)
    meta = f"Panel {escape(PANEL_NAMES.get(result.cfg['panel'], result.cfg['panel']))} &middot; PepScout {escape(result.provenance['pepscout_version'])}"
    if generated:
        meta += f" &middot; generated {escape(generated)}"
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{escape(title)}</title><style>{_CSS}</style></head><body>"
            f'<header class="top"><h1>{escape(title)}</h1><p>{meta}</p></header><nav class="toc">{nav}</nav><main>{body}</main>'
            f'<footer><p>{escape(DISCLAIMER)}</p><p>{escape(predicted_by(result.provenance))}</p></footer>{_EXPAND_JS}</body></html>')


def write_report(result: ScreenResult, path, **kw) -> None:
    from pathlib import Path
    Path(path).write_text(render_report(result, **kw), encoding="utf-8", newline="\n")
