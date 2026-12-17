"""Real-browser regression check of every section and control at one viewport width (needs playwright and a running app).

    python scripts/ui_regression.py 360 http://127.0.0.1:7860 evidence/ui
Writes PASS/FAIL lines, a JSON result file and screenshots into the output folder. Phone checks use the width of the
test phone (TECNO Spark 20 is about 360 px wide in Chrome).
"""
import os
import sys
import json
from playwright.sync_api import sync_playwright
W = int(sys.argv[1]); H = 844 if W < 600 else 900
URL = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:7860"
OUT = sys.argv[3] if len(sys.argv) > 3 else "evidence/ui"
os.makedirs(OUT, exist_ok=True)
UPLOAD = os.path.join(OUT, "upload_demo.csv")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from pepscout import webflow  # noqa: E402
import shutil  # noqa: E402
shutil.copy(webflow.demo_dataset_path(), UPLOAD)
res = []; errs = []
def ok(name, cond, note=""):
    res.append((name, bool(cond), note)); print(("PASS " if cond else "FAIL ") + name, note)
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": W, "height": H}, has_touch=W < 600)
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL, wait_until="domcontentloaded"); pg.wait_for_selector("#nav-home", timeout=60000)
    sw = lambda: pg.evaluate("document.documentElement.scrollWidth")
    shot = lambda n: pg.screenshot(path=os.path.join(OUT, f"ui_{W}_{n}.png"))
    ok("no sideways page scroll (home)", sw() <= W, f"scrollWidth={sw()}")
    for k in ("home","data","inspect","screen","results","suggest","report","about"):
        pg.click(f"#nav-{k}"); pg.wait_for_timeout(250)
        vis = pg.locator("#ps-main h2:visible").count()
        ok(f"nav {k}: section shows", vis >= 1)
    pg.click("#nav-home"); pg.click("#btn-demo-home"); pg.wait_for_selector(".ps-fig", timeout=60000); pg.wait_for_timeout(1500)
    ok("demo loads and jumps to Inspect", pg.locator(".ps-fig").count() >= 3, f"figs={pg.locator('.ps-fig').count()}")
    ok("inspect no sideways scroll", sw() <= W, f"{sw()}")
    shot("inspect")
    ok("inspect table has rows", pg.locator("table").count() >= 1)
    # selection
    pg.get_by_label("How many peptides to screen", exact=False).first.fill("120")
    pg.click("#btn-sel"); pg.wait_for_timeout(1500)
    ok("sample selection confirms", pg.get_by_text("Selected", exact=False).first.is_visible())
    # expand a chart
    pg.locator(".ps-fbtn[data-act=expand]").first.click(); pg.wait_for_selector(".ps-lb"); pg.keyboard.press("Escape")
    ok("chart expand/close", pg.locator(".ps-lb").count() == 0)
    # screen
    pg.click("#btn-to-screen"); pg.wait_for_timeout(500)
    ok("to-screen button works", pg.locator("#btn-run-screen").is_visible())
    pg.click("#btn-run-screen")
    try:
        pg.wait_for_selector(".ps-track, .ps-steps, .ps-step", timeout=15000); ok("screening tracker animates", True)
    except Exception: ok("screening tracker animates", False)
    shot("screening")
    try:
        pg.wait_for_selector("#btn-to-report", state="visible", timeout=120000); ok("auto-navigates to Results", True)
    except Exception: ok("auto-navigates to Results", False)
    pg.wait_for_timeout(1500); shot("results")
    ok("results no sideways scroll", sw() <= W, f"{sw()}")
    ok("results table rows", pg.locator("table").count() >= 1)
    for tab in ("Charts", "Peptide", "Table"):
        try:
            pg.get_by_role("tab", name=tab).first.click(); pg.wait_for_timeout(700); ok(f"tab {tab} reachable", True)
        except Exception as e: ok(f"tab {tab} reachable", False, str(e)[:60])
    pg.get_by_role("tab", name="Charts").first.click(); pg.wait_for_timeout(800); shot("charts")
    ok("charts tab has figures", pg.locator(".ps-fig:visible").count() >= 2, f"{pg.locator('.ps-fig:visible').count()}")
    pg.get_by_role("tab", name="Peptide").first.click(); pg.wait_for_timeout(500)
    # choose a peptide: click first row cell of table if exists; else dropdown
    shot("onepeptide")
    # panel dropdown opens fully inside viewport
    pg.click("#nav-data"); pg.wait_for_timeout(300)
    dd = pg.locator("[role=combobox],input[role=listbox]").first
    try:
        dd.click(); pg.wait_for_timeout(400)
        opts = pg.locator("[role=option]:visible"); n = opts.count()
        box = opts.first.bounding_box() if n else None
        ok("dropdown list visible and inside viewport", n > 0 and box and box["x"] >= 0 and box["x"] + box["width"] <= W + 1, f"opts={n} box={box}")
        pg.keyboard.press("Escape")
    except Exception as e: ok("dropdown list visible and inside viewport", False, str(e)[:80])
    # data source controls
    for label, sel in (("Download from DBAASP", "#btn-download-dbaasp"), ("Download from APD", "#btn-download-apd"), ("Upload my own file", "#btn-load-upload"), ("Try the SYNTHETIC", "#btn-demo")):
        pg.get_by_text(label, exact=False).first.click(); pg.wait_for_timeout(300)
        ok(f"data source {label}: action button visible", pg.locator(sel).is_visible())
    pg.get_by_text("Download from DBAASP", exact=False).first.click()
    n = pg.get_by_label("How many peptides to fetch", exact=False).first; n.fill("1500"); pg.get_by_text("All available").first.click()
    ok("DBAASP number box accepts >400 and all-available checkbox", n.input_value() == "1500")
    pg.click("#btn-test-conn"); pg.wait_for_timeout(4000)
    ok("test connection answers (friendly message)", pg.locator(".ps-banner:visible").count() >= 1)
    shot("data")
    # upload
    pg.get_by_text("Upload my own file").first.click(); pg.wait_for_timeout(300)
    pg.set_input_files("input[type=file]", UPLOAD); pg.wait_for_timeout(800)
    pg.click("#btn-load-upload")
    try:
        pg.wait_for_selector(".ps-fig", timeout=60000); ok("upload: file loads and inspects", True)
    except Exception: ok("upload: file loads and inspects", False)
    pg.wait_for_timeout(1000); ok("upload no sideways scroll", sw() <= W, f"{sw()}")
    # suggest
    pg.click("#nav-suggest"); pg.wait_for_timeout(300)
    ok("suggest run button visible", pg.locator("#btn-run-suggest").is_visible())
    pg.click("#btn-run-suggest")
    try:
        pg.wait_for_selector("#btn-sug-screen", state="visible", timeout=120000); ok("suggest produces suggestions", True)
    except Exception: ok("suggest produces suggestions", False)
    pg.wait_for_timeout(800); shot("suggest"); ok("suggest no sideways scroll", sw() <= W, f"{sw()}")
    # report
    pg.click("#nav-report"); pg.wait_for_timeout(300); pg.click("#btn-build-report")
    try:
        pg.wait_for_selector("iframe", timeout=90000); ok("report builds with preview", True)
    except Exception: ok("report builds with preview", False)
    pg.wait_for_timeout(1000); shot("report"); ok("report no sideways scroll", sw() <= W, f"{sw()}")
    pg.click("#nav-about"); pg.wait_for_timeout(300); shot("about"); ok("about no sideways scroll", sw() <= W, f"{sw()}")
    ok("no JS page errors", not errs, "; ".join(errs)[:200])
    b.close()
json.dump(res, open(os.path.join(OUT, f"ui_{W}.json"), "w"))
print("SUMMARY", W, sum(1 for r in res if r[1]), "/", len(res))
