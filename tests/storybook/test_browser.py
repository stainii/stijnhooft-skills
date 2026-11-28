"""The book in a real browser, at four screen sizes: it renders, fits, and the journey map is drawn.

This repo's CI runs it; a user's book is never checked this way. It needs Playwright and Chromium:
    pip install playwright && python -m playwright install chromium
Without them, the tests skip.
"""
import unittest

from helpers import GitSandbox
from test_storybook import ORDER, ORDER_BASE, ORDER_NOW, ORDER_TEST, TEST_BASE, TEST_NOW, book

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

SIZES = [(375, 812), (768, 1024), (1280, 800), (1920, 1080)]
SMALLEST_TEXT = 9  # px, for HTML text; the pictures' SVG text scales with the picture


def full_book():
    """Every part of the map: layers, a grey stop, a gone stop, a branch, the cover's answer."""
    return book(
        cover={"title": "Big orders cost too much", "text": "A customer paid full price for 200 euro.",
               "answer": "An order above 100 euro now gets 10 euro off.",
               "applies": ["orders", "the total"], "unchanged": ["the report"]},
        journey=[
            {"id": "order", "g": "When", "label": "You order", "layer": "Shop", "title": "You order for 200 euro",
             "code": [f"{ORDER}:6-8"], "symbols": ["total"]},
            {"grey": "Checkout", "at": f"{ORDER}:5-5", "layer": "API"},
            {"gone": "Old price check", "was": ORDER, "layer": "API"},
            {"id": "discount", "g": "Then", "label": "Discount", "layer": "Domain",
             "title": "The order gets 10 euro off", "code": [f"{ORDER}:10-12"], "symbols": ["discount"],
             "why": [{"title": "A fixed amount.", "text": "The shop asked for it.", "from": "you", "claim": True}],
             "checks": [{"id": "edge", "sev": "med", "kind": "assumption", "title": "Is 100 euro itself a big order?",
                         "ask": "Your decision: keep > 100, or use >= 100?"}]},
            {"id": "extra", "g": "Then", "label": "Extra code", "layer": "Shop", "title": "One more method",
             "code": [f"{ORDER}:14-16"]},
        ],
        branches=[{"id": "small", "from": "discount", "label": "A small order",
                   "pages": [{"id": "small-1", "g": "Given", "label": "Small", "title": "50 euro gets nothing off",
                              "code": [f"{ORDER}:10-12"]}]}],
    )


@unittest.skipIf(sync_playwright is None, "needs Playwright: pip install playwright && python -m playwright install chromium")
class BrowserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        repo = cls.repo = GitSandbox()
        repo.write(ORDER, ORDER_BASE)
        repo.write(ORDER_TEST, TEST_BASE)
        base = repo.commit("base")
        repo.write(ORDER, ORDER_NOW)
        repo.write(ORDER_TEST, TEST_NOW)
        repo.gather("--base", base)
        repo.write_book(full_book())
        r = repo.build()
        assert r.returncode == 0, r.stdout + r.stderr
        cls.url = (repo.root / "books/b.html").as_uri()
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.repo.close()

    def open(self, width, height, page_id="cover"):
        page = self.browser.new_page(viewport={"width": width, "height": height})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: m.type == "error" and errors.append(m.text))
        page.goto(f"{self.url}#{page_id}")
        page.wait_for_timeout(100)
        self.addCleanup(page.close)
        return page, errors

    def test_every_page_renders_without_errors_at_every_size(self):
        for width, height in SIZES:
            with self.subTest(size=f"{width}x{height}"):
                page, errors = self.open(width, height)
                seen = []
                for _ in range(20):
                    seen.append(page.eval_on_selector(".page.on", "p => p.dataset.id"))
                    self.assertTrue(page.inner_text(".page.on h1").strip(), seen[-1])
                    if seen[-1] == "end":
                        break
                    page.click("#next")
                self.assertEqual(seen, ["cover", "order", "discount", "extra", "behind", "end"])
                self.assertEqual(errors, [])

    def test_nothing_is_wider_than_the_screen(self):
        for width, height in SIZES:
            for page_id in ["cover", "discount", "small-1", "end"]:
                with self.subTest(size=f"{width}x{height}", page=page_id):
                    page, _ = self.open(width, height, page_id)
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                    self.assertLessEqual(page.eval_on_selector(".page.on", "p => p.scrollWidth - p.clientWidth"), 0)

    def test_no_text_is_too_small_to_read(self):
        smallest = """() => Math.min(...[...document.querySelectorAll('body *')]
            .filter(e => !e.closest('svg') && e.offsetParent && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()))
            .map(e => parseFloat(getComputedStyle(e).fontSize)))"""
        for width, height in SIZES:
            for page_id in ["cover", "discount", "end"]:
                with self.subTest(size=f"{width}x{height}", page=page_id):
                    page, _ = self.open(width, height, page_id)
                    self.assertGreaterEqual(page.evaluate(smallest), SMALLEST_TEXT)

    def test_the_map_has_one_lane_per_layer_in_journey_order_and_marks_each_stop(self):
        page, _ = self.open(1280, 800, "discount")
        self.assertEqual(page.eval_on_selector_all(".lane", "ls => ls.map(l => l.textContent)"),
                         ["01Shop", "02API", "03Domain", "⑂Other paths"])
        marks = page.eval_on_selector_all("#map .cell:not(.branches) .stop", "ss => ss.map(s => s.className)")
        self.assertEqual(len(marks), 5)
        for cls, mark in zip(marks, ["m-changed", "m-same", "m-removed", "m-changed", "m-changed"]):
            self.assertIn(mark, cls)
        self.assertIn("heart-stop", marks[3])
        self.assertEqual(page.eval_on_selector_all("#map .chip", "cs => cs.length"), 1)

    def test_the_map_draws_a_wire_between_each_two_stops(self):
        page, _ = self.open(1280, 800, "order")
        wire = page.eval_on_selector(".wires path", "p => p.getAttribute('d')")
        self.assertEqual(wire.count("L"), 2 * 4)  # five stops, four wires; each wire ends in an arrowhead of two lines

    def test_the_map_puts_the_page_in_focus_and_dims_the_rest(self):
        page, _ = self.open(1280, 800, "discount")
        self.assertEqual(page.eval_on_selector_all("#map .stop.on", "ss => ss.map(s => s.dataset.go)"), ["discount"])
        self.assertTrue(page.eval_on_selector("#map", "m => m.classList.contains('focus')"))
        opacity = page.eval_on_selector('#map .stop[data-go="order"]', "s => getComputedStyle(s).opacity")
        self.assertLess(float(opacity), 1)

        cover, _ = self.open(1280, 800, "cover")
        self.assertFalse(cover.eval_on_selector("#map", "m => m.classList.contains('focus')"))

    def test_a_branch_page_keeps_its_fork_in_focus(self):
        page, _ = self.open(1280, 800, "small-1")
        self.assertEqual(page.eval_on_selector_all("#map .chip.on", "cs => cs.length"), 1)
        opacity = page.eval_on_selector('#map .stop[data-go="discount"]', "s => getComputedStyle(s).opacity")
        self.assertEqual(float(opacity), 1)

    def test_every_page_leads_back_to_the_cover(self):
        for way in ["#bk .stop[data-go=cover]", "#t"]:
            with self.subTest(way=way):
                page, _ = self.open(1280, 800, "small-1")
                page.click(way)
                self.assertEqual(page.eval_on_selector(".page.on", "p => p.dataset.id"), "cover")

    def test_the_cover_gives_the_answer_and_its_scope(self):
        page, _ = self.open(1280, 800)
        self.assertIn("now gets 10 euro off", page.inner_text(".answer p"))
        self.assertEqual(page.eval_on_selector_all(".applies .sc", "cs => cs.map(c => c.textContent)"),
                         ["orders", "the total", "the report"])


if __name__ == "__main__":
    unittest.main()
