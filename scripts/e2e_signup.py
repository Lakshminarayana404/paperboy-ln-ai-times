"""End-to-end check: open the live sign-up page, sign up a test reader, and screenshot each step."""
import sys
from playwright.sync_api import sync_playwright

site, email, out = sys.argv[1], sys.argv[2], sys.argv[3]
with sync_playwright() as p:
    page = p.chromium.launch().new_page(viewport={"width": 1280, "height": 1000})
    page.goto(site, wait_until="networkidle")
    page.screenshot(path=f"{out}/1-site.png")
    page.fill("#name", "Lakshmi")
    page.fill("#email", email)
    page.fill("#role", "AI Engineer")
    page.fill("#exp", "6")
    page.fill("#stack", "Python, LangGraph, GCP")
    page.wait_for_timeout(300)
    page.screenshot(path=f"{out}/2-filled.png")
    page.click("#go")
    page.wait_for_selector("#msg:not(.hidden)", timeout=15000)
    page.wait_for_timeout(500)
    page.locator("#f").screenshot(path=f"{out}/3-submitted.png")
    print("SITE SAYS:", page.inner_text("#msg"))
