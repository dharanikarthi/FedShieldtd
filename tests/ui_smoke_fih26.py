"""Click-through test of the FIH26 network pages, using the locally installed Microsoft Edge (no browser download).

    python tests/ui_smoke_fih26.py [base_url] [out_dir]

Signs in through the real login page on the "FIH26 network" tab as a bank officer, the network operator and the RBI
desk, opens every page in their menu, and fails on any uncaught page error, console error, horizontal scroll or a
missing key section (final leaderboard, full-data comparison, alert queue).
"""
import os
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8077"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "ui_test_shots/fih26")
OUT.mkdir(parents=True, exist_ok=True)
PERSONAS = {   # login button text -> pages in that role's menu, with text each page must show
    "Unnati Small Finance Bank": {"/fih26/desk": "Today", "/fih26/results": "FIH 2026 final leaderboard", "/": None, "/story": None,
                                  "/stream": None, "/fraud-map": None, "/scam-simulator": None, "/feature-store": None},
    "FIH26 consortium network operator": {"/fih26/network-home": None, "/fih26/results": "FedShield on the full data",
                                          "/training": None, "/network": None},
    "RBI supervisory desk": {"/fih26/results": "Another way to federate", "/supervision": None},
}
problems = []


def watch(page, tag):
    page.on("pageerror", lambda e: problems.append(f"[{tag}] page error: {e}"))
    page.on("console", lambda m: m.type == "error" and "favicon" not in m.text and
            problems.append(f"[{tag}] console error: {m.text[:200]}"))


def check(cond, msg):
    if not cond:
        problems.append(msg)
    print(("ok   " if cond else "FAIL ") + msg)


def login(page, persona):
    page.goto(BASE + "/")
    page.evaluate("localStorage.clear()")
    page.goto(BASE + "/")
    page.get_by_role("tab", name=re.compile("FIH26 network")).click()
    page.get_by_role("button", name=re.compile(re.escape(persona))).first.click()
    page.get_by_role("button", name=re.compile("^Sign in as")).click()
    page.wait_for_selector("main", timeout=15000)


with sync_playwright() as p:
    br = p.chromium.launch(channel=os.environ.get("UI_BROWSER", "msedge"), headless=True)
    for w, h, tag in ((1440, 1000, "desktop"), (390, 844, "phone")):
        ctx = br.new_context(viewport={"width": w, "height": h})
        page = ctx.new_page()
        watch(page, tag)
        for persona, paths in PERSONAS.items():
            login(page, persona)
            for path, must in paths.items():
                page.goto(BASE + path)
                page.wait_for_timeout(2500)
                if must:
                    try:
                        page.wait_for_selector(f"text={must}", timeout=20000)
                        ok = True
                    except Exception:
                        ok = False
                    check(ok, f"[{tag}] {persona.split()[0]} {path} shows '{must}'")
                name = f"{tag}_{persona.split()[0]}_{path.strip('/').replace('/', '_') or 'overview'}"
                page.screenshot(path=str(OUT / f"{name}.png"), full_page=True)
                sw = page.evaluate("document.documentElement.scrollWidth")
                check(sw <= w + 1, f"[{tag}] {persona.split()[0]} {path} no horizontal scroll (scrollWidth {sw} vs {w})")
        ctx.close()
    br.close()

print("\n%d problem(s)" % len(problems))
for x in problems:
    print(" -", x)
sys.exit(1 if problems else 0)
