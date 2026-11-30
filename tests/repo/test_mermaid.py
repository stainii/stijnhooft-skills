"""Every Mermaid diagram in the docs and the review-brief fixtures parses, with the real Mermaid.

check.py only checks the shape of a diagram; this runs Mermaid itself, in a browser. It needs
Playwright, Chromium and the network (Mermaid comes from a CDN):
    pip install playwright && python -m playwright install chromium
Without them, the tests skip. This repo's CI runs them.
"""
import re
import unittest
from pathlib import Path

from test_repo import ROOT, docs

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

MERMAID = "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"
FIXTURES = ROOT / "tests" / "review-brief" / "fixtures"


def diagrams():
    files = list(docs()) + sorted(FIXTURES.glob("*.md"))
    for path in files:
        text = path.read_text(encoding="utf-8")
        for n, block in enumerate(re.findall(r"^```mermaid[ \t]*\n(.*?)^```", text, re.S | re.M), 1):
            yield f"{path.relative_to(ROOT)} #{n}", block


@unittest.skipIf(sync_playwright is None, "needs Playwright")
class Mermaid(unittest.TestCase):
    def test_every_diagram_parses(self):
        found = list(diagrams())
        self.assertTrue(found)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.set_content("<html><body></body></html>")
            page.add_script_tag(url=MERMAID)
            page.evaluate("mermaid.initialize({startOnLoad: false})")
            for name, block in found:
                with self.subTest(diagram=name):
                    error = page.evaluate(
                        "async d => { try { await mermaid.parse(d); return null } catch (e) { return String(e.message || e) } }",
                        block)
                    self.assertIsNone(error)
            browser.close()


if __name__ == "__main__":
    unittest.main()
