"""Look and feel of the web app: icons, colours, large type, animated progress.

No web fonts and no external requests (works on slow links). Colours adapt to light and dark mode.
"""
from __future__ import annotations

import urllib.parse

# 24x24 line icons (stroke paths). Used for the navigation, section headers and buttons.
ICONS = {
    "home": '<path d="M3 11l9-8 9 8"/><path d="M5 10v10h5v-6h4v6h5V10"/>',
    "data": '<ellipse cx="12" cy="5.5" rx="7.5" ry="3"/><path d="M4.5 5.5v13c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3v-13"/><path d="M4.5 12c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3"/>',
    "inspect": '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M21 21l-5.2-5.2"/><path d="M8 12.5v-2M10.5 12.5V8M13 12.5v-3"/>',
    "screen": '<path d="M3 4h18l-7 8.5V19l-4 2v-8.5z"/>',
    "results": '<path d="M4 20V4"/><path d="M4 20h16"/><rect x="7" y="11" width="3" height="6" rx=".6"/><rect x="12" y="7" width="3" height="10" rx=".6"/><rect x="17" y="13" width="3" height="4" rx=".6"/>',
    "suggest": '<path d="M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8z"/><path d="M19 15l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z"/>',
    "report": '<path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4"/><path d="M9 12h7M9 15.5h7M9 19h4"/>',
    "about": '<circle cx="12" cy="12" r="9"/><path d="M12 11v6"/><path d="M12 7.5v.5"/>',
    "download": '<path d="M12 4v11"/><path d="M7.5 11l4.5 4.5 4.5-4.5"/><path d="M5 20h14"/>',
    "upload": '<path d="M12 16V5"/><path d="M7.5 9L12 4.5 16.5 9"/><path d="M5 20h14"/>',
    "play": '<path d="M7 4.5v15l12-7.5z"/>',
    "flask": '<path d="M9 3h6"/><path d="M10 3v6l-5.5 9.2A2 2 0 006.2 21h11.6a2 2 0 001.7-2.8L14 9V3"/><path d="M7.5 15h9"/>',
    "shield": '<path d="M12 3l8 3v6c0 4.5-3.2 7.8-8 9-4.8-1.2-8-4.5-8-9V6z"/><path d="M8.5 12l2.5 2.5L15.5 10"/>',
}


def icon_svg(name: str, size: int = 22, color: str = "currentColor") -> str:
    return (f'<svg class="ps-ic" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>')


def _mask_url(name: str) -> str:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="black" stroke-width="1.8" '
           f'stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')
    return "url(\"data:image/svg+xml," + urllib.parse.quote(svg) + "\")"


NAV = [  # (key, label, icon)
    ("home", "Home", "home"),
    ("data", "Data", "data"),
    ("inspect", "Inspect", "inspect"),
    ("screen", "Screen", "screen"),
    ("results", "Results", "results"),
    ("suggest", "Suggest", "suggest"),
    ("report", "Report", "report"),
    ("about", "About", "about"),
]


def _icon_rules() -> str:
    rules = []
    for key, _, icon in NAV:
        rules.append(f"#nav-{key}::before{{-webkit-mask-image:{_mask_url(icon)};mask-image:{_mask_url(icon)}}}")
    for sel, icon in (("#btn-download-apd,#btn-download-dbaasp", "download"), ("#btn-load-upload", "upload"),
                      ("#btn-run-screen,#btn-run-suggest,#btn-sug-screen,#btn-to-screen", "play"),
                      ("#btn-build-report,#btn-to-report", "report"), ("#btn-test-conn", "shield"),
                      ("#btn-demo,#btn-demo-home", "flask"), ("#btn-start", "data"), ("#btn-sel", "inspect"),
                      ("#btn-bench", "results")):
        for one in sel.split(","):  # a pseudo-element must be attached to every selector, not just the last
            rules.append(f"{one}::before{{display:inline-block;-webkit-mask-image:{_mask_url(icon)};mask-image:{_mask_url(icon)}}}")
    return "\n".join(rules)


def section_header(icon: str, title: str, blurb: str) -> str:
    return (f'<div class="ps-sechead"><span class="ps-chip">{icon_svg(icon, 26)}</span>'
            f'<div><h2>{title}</h2><p>{blurb}</p></div></div>')


BASE_CSS = """
:root{--ps-acc:#0b7285;--ps-acc2:#e8590c;--ps-line:var(--border-color-primary,#dde3e8);--ps-soft:rgba(11,114,133,.08)}
.gradio-container{font-size:18px !important;max-width:1280px !important;margin-inline:auto}
.gradio-container *{--text-md:18px}
label,.prose,.block label span{font-size:17px !important}
h1,h2,h3{letter-spacing:-.01em}
/* top brand bar */
.ps-brand{display:flex;align-items:center;gap:16px;padding:18px 22px;border-radius:18px;color:#fff;
  background:linear-gradient(115deg,#0b7285 0%,#1864ab 60%,#5f3dc4 120%);margin-bottom:14px}
.ps-brand h1{margin:0;font-size:2rem;color:#fff}.ps-brand p{margin:2px 0 0;opacity:.92;font-size:1rem}
.ps-brand .ps-logo{width:54px;height:54px;border-radius:14px;background:rgba(255,255,255,.18);display:grid;place-items:center}
.ps-pill{margin-left:auto;background:rgba(255,255,255,.18);padding:6px 14px;border-radius:999px;font-size:.9rem;white-space:nowrap}
/* shell: sidebar + content */
#ps-shell{gap:18px !important;align-items:flex-start !important;flex-wrap:nowrap !important}
#ps-nav{position:sticky;top:12px;min-width:210px !important;max-width:230px;padding:12px;border:1px solid var(--ps-line);
  border-radius:18px;background:var(--block-background-fill);gap:6px !important}
.ps-navbtn{justify-content:flex-start !important;text-align:left !important;gap:12px !important;font-size:1.05rem !important;
  padding:12px 14px !important;border-radius:12px !important;border:1px solid transparent !important;
  background:transparent !important;color:var(--body-text-color) !important;box-shadow:none !important;position:relative}
.ps-act::before{display:none}
.ps-navbtn::before,.ps-act::before{content:"";width:22px;height:22px;flex:none;background:currentColor;display:inline-block;
  -webkit-mask-repeat:no-repeat;mask-repeat:no-repeat;-webkit-mask-size:contain;mask-size:contain;margin-right:10px;vertical-align:-5px}
.ps-navbtn:hover{background:var(--ps-soft) !important}
.ps-navbtn.primary{background:linear-gradient(115deg,#0b7285,#1864ab) !important;color:#fff !important;font-weight:700}
.ps-act{font-size:1.05rem !important;border-radius:12px !important}
#ps-main{min-width:0 !important}
.ps-sechead{display:flex;gap:14px;align-items:center;margin:2px 0 12px}
.ps-sechead h2{margin:0;font-size:1.65rem}.ps-sechead p{margin:2px 0 0;color:var(--body-text-color-subdued)}
.ps-chip{width:46px;height:46px;border-radius:14px;background:var(--ps-soft);color:var(--ps-acc);display:grid;place-items:center;flex:none}
/* cards and tiles */
.ps-tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:8px 0}
.ps-tile{border:1px solid var(--ps-line);border-radius:16px;padding:14px 16px;background:var(--block-background-fill)}
.ps-num{font-size:2rem;font-weight:800;color:var(--ps-acc);line-height:1.1}.ps-lab{font-weight:600;margin-top:2px}
.ps-hint{color:var(--body-text-color-subdued);font-size:.85rem}
.ps-banner{border-radius:14px;padding:12px 16px;margin:8px 0;border:1px solid var(--ps-line);font-size:1rem}
.ps-banner ul{margin:.3rem 0 .1rem 1.1rem}
.ps-info{background:rgba(24,100,171,.08)}.ps-ok{background:rgba(47,158,68,.12)}
.ps-warn{background:rgba(245,159,0,.14)}.ps-error{background:rgba(224,49,49,.12)}
.ps-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(380px,1fr));gap:14px;margin:10px 0}
.ps-fig{border:1px solid var(--ps-line);border-radius:16px;padding:8px;background:#fff}
.ps-fig svg{display:block;width:100%;height:auto}.ps-cap{padding:6px 10px;color:#52606d;font-size:.9rem}
.ps-fact{display:inline-flex;flex-direction:column;margin:4px 18px 4px 0}.ps-fact span{color:var(--body-text-color-subdued);font-size:.85rem}
.ps-seq{display:block;padding:10px 12px;border:1px solid var(--ps-line);border-radius:10px;overflow-wrap:anywhere;font-size:1rem}
.ps-h3{margin:.4rem 0}
.ps-table{border-collapse:collapse;width:100%}.ps-table th,.ps-table td{border-bottom:1px solid var(--ps-line);padding:6px 10px;text-align:left}
/* home */
.ps-hero{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px;margin:12px 0}
.ps-step-card{border:1px solid var(--ps-line);border-radius:18px;padding:18px;background:var(--block-background-fill)}
.ps-step-card .ps-chip{margin-bottom:10px}.ps-step-card h3{margin:.2rem 0}.ps-step-card p{margin:0;color:var(--body-text-color-subdued)}
.ps-rule{border-left:5px solid var(--ps-acc2);padding:8px 14px;margin:12px 0;border-radius:6px;background:rgba(232,89,12,.08)}
/* animated screening tracker */
.ps-run{border:1px solid var(--ps-line);border-radius:18px;padding:18px 20px;background:var(--block-background-fill);margin:10px 0}
.ps-steps{display:flex;flex-wrap:wrap;gap:8px 18px;margin-bottom:14px}
.ps-step{display:flex;align-items:center;gap:8px;font-weight:600;color:var(--body-text-color-subdued)}
.ps-dot{width:30px;height:30px;border-radius:50%;display:grid;place-items:center;border:2px solid var(--ps-line);font-size:.9rem}
.ps-step.ps-done{color:#2f9e44}.ps-step.ps-done .ps-dot{background:#2f9e44;border-color:#2f9e44;color:#fff}
.ps-step.ps-now{color:var(--ps-acc)}.ps-step.ps-now .ps-dot{border-color:var(--ps-acc);color:var(--ps-acc);animation:ps-pulse 1.2s ease-in-out infinite}
@keyframes ps-pulse{0%{box-shadow:0 0 0 0 rgba(11,114,133,.55)}70%{box-shadow:0 0 0 12px rgba(11,114,133,0)}100%{box-shadow:0 0 0 0 rgba(11,114,133,0)}}
.ps-bar{height:14px;border-radius:999px;background:var(--ps-line);overflow:hidden}
.ps-fill{height:100%;border-radius:999px;transition:width .35s ease;
  background:linear-gradient(90deg,#0b7285,#3bc9db,#0b7285);background-size:200% 100%;animation:ps-shimmer 1.4s linear infinite}
@keyframes ps-shimmer{from{background-position:200% 0}to{background-position:-200% 0}}
.ps-runmsg{display:flex;align-items:center;gap:10px;margin-top:12px;font-size:1.05rem}
.ps-time{margin-left:auto;color:var(--body-text-color-subdued);font-variant-numeric:tabular-nums}
.ps-spin{width:18px;height:18px;border-radius:50%;border:3px solid var(--ps-line);border-top-color:var(--ps-acc);animation:ps-rot .8s linear infinite}
@keyframes ps-rot{to{transform:rotate(360deg)}}
.ps-idle{color:var(--body-text-color-subdued);padding:10px 4px}
@media (prefers-reduced-motion:reduce){.ps-fill,.ps-spin,.ps-step.ps-now .ps-dot{animation:none}}
/* phones: sidebar becomes a scrolling bar */
@media (max-width:860px){
  #ps-shell{flex-direction:column !important}
  #ps-nav{position:static;display:grid !important;grid-template-columns:repeat(4,1fr);max-width:none !important;width:100% !important;min-width:0 !important;padding:8px;gap:6px !important}
  #ps-nav>*:nth-child(n+9){grid-column:1/-1}
  .ps-navbtn{flex-direction:column !important;justify-content:center !important;text-align:center !important;gap:2px !important;
    padding:8px 2px !important;font-size:.82rem !important;min-width:0 !important}
  .ps-navbtn::before{margin-right:0 !important;width:24px;height:24px}
  .ps-brand{flex-wrap:wrap}.ps-pill{margin-left:0}
}
"""


def css() -> str:
    return BASE_CSS + "\n" + _icon_rules()


def make_theme():
    import gradio as gr
    return gr.themes.Soft(primary_hue="teal", secondary_hue="orange", neutral_hue="slate",
                          text_size="lg", radius_size="lg", spacing_size="md",
                          font=[gr.themes.Font("system-ui"), gr.themes.Font("Segoe UI"), gr.themes.Font("Roboto"), gr.themes.Font("sans-serif")])
