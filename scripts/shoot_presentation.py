"""Pictures of the finished slides: small ones for the overview (key O) and one for the README.

Needs `pip install playwright` and an installed Microsoft Edge or Chrome. Nothing is downloaded.
"""
import io
import os
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "presentation" / "index.html"
THUMBS = PAGE.parent / "img" / "thumbs"

if __name__ == "__main__":
    THUMBS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=os.environ.get("BROWSER_CHANNEL", "msedge"))
        page = browser.new_context(viewport={"width": 1920, "height": 1080}, offline=True).new_page()
        page.goto(PAGE.as_uri())
        page.wait_for_function("window.DECK && DECK.ready", timeout=60000)
        page.add_style_tag(content="#ask, #progress { display: none !important }")
        for i in range(page.evaluate("DECK.scenes.length")):
            page.evaluate("i => DECK.go(i, i === 0 || i === 12 ? 0 : DECK.scenes[i].steps - 1, false)", i)
            page.wait_for_timeout(900)
            img = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
            img.resize((640, 360), Image.LANCZOS).save(THUMBS / f"{i + 1:02d}.jpg", quality=80, optimize=True)
            if i == 3:
                img.resize((1600, 900), Image.LANCZOS).save(ROOT / "assets" / "presentation.jpg", quality=88, optimize=True)
        browser.close()
    print(len(list(THUMBS.glob("*.jpg"))), "small pictures and assets/presentation.jpg", file=sys.stdout)
