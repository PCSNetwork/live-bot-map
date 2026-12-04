#!/usr/bin/env python3
"""Headless screenshots of the map pages. Usage: screenshot.py <base-url> <out-dir>"""
import sys
from playwright.sync_api import sync_playwright
base, out = sys.argv[1].rstrip("/"), sys.argv[2]
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--headless=new"])
    pg = b.new_page(viewport={"width": 1600, "height": 950})
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    for name, file in [("map", "index.html"), ("constellation", "constellation.html"), ("list", "list.html")]:
        pg.goto(f"{base}/{file}", wait_until="networkidle")
        pg.wait_for_timeout(4500)
        pg.screenshot(path=f"{out}/{name}.png", full_page=(name == "list"))
    print("console errors:", errs)
    b.close()
