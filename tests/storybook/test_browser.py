"""The book in a real browser, at four screen sizes: it renders, fits, and the journey map is drawn.

This repo's CI runs it; a user's book is never checked this way. It needs Playwright and Chromium:
    pip install playwright && python -m playwright install chromium
Without them, the tests skip.
"""
import unittest

from helpers import GitSandbox
from test_storybook import ORDER, ORDER_BASE, ORDER_NOW, ORDER_TEST, TEST_BASE, TEST_NOW, book, lines_book, said

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

SIZES = [(375, 812), (768, 1024), (1280, 800), (1920, 1080)]
SMALLEST_TEXT = 9  # px, for HTML text; the pictures' SVG text scales with the picture


def full_book():
    """Every part of the map: layers, a grey stop, a gone stop, a branch, the cover's answer and the plan."""
    return book(
        cover={"title": "Big orders cost too much", "text": "A customer paid full price for 200 euro.",
               "answer": "An order above 100 euro now gets 10 euro off."},
        plan={"items": [{"name": "Prices", "state": "done", "link": "https://example.com/1"},
                        {"name": "Discount", "state": "this"}, {"name": "Coupons", "state": "next"},
                        {"name": "Gift cards", "state": "later"}, {"name": "Loyalty", "state": "later"}],
              "next": "Coupons, on top of this branch.", "stacksOn": "prices"},
        journey=[
            {"id": "order", "g": "When", "label": "You order", "layer": "Shop", "title": "You order for 200 euro",
             "code": said(f"{ORDER}:6-8"), "symbols": ["total"]},
            {"grey": "Checkout", "at": f"{ORDER}:5-5", "layer": "API"},
            {"gone": "Old price check", "was": ORDER, "layer": "API"},
            {"id": "discount", "g": "Then", "label": "Discount", "layer": "Domain",
             "title": "The order gets 10 euro off", "code": said(f"{ORDER}:10-12"), "symbols": ["discount"],
             "pictures": [{"label": "Before", "tone": "before", "timeline": {
                 "from": "2026-03-01", "to": "2026-04-30",
                 "arrows": [{"from": "2026-03-01", "to": "2026-03-04", "text": "+3 → 4 Mar, already past", "tone": "bad"}],
                 "marks": [{"at": "2026-04-29", "text": "the day you paid the full price"}]}}],
             "why": [{"title": "A fixed amount.", "text": "The shop asked for it.", "from": "you", "claim": True}],
             "checks": [{"id": "edge", "sev": "med", "kind": "assumption", "title": "Is 100 euro itself a big order?",
                         "ask": "Your decision: keep > 100, or use >= 100?"}]},
            {"id": "extra", "g": "Then", "label": "Extra code", "layer": "Shop", "title": "One more method",
             "code": said(f"{ORDER}:6-8", f"{ORDER}:14-16")},
        ],
        branches=[{"id": "small", "from": "discount", "label": "A small order",
                   "pages": [{"id": "small-1", "g": "Given", "label": "Small", "title": "50 euro gets nothing off",
                              "code": said(f"{ORDER}:10-12")}]},
                  {"id": "gift", "from": "extra", "label": "A gift card instead of money",
                   "pages": [{"id": "gift-1", "g": "Given", "label": "Gift", "title": "A gift card pays",
                              "code": said(f"{ORDER}:14-16")}]}],
        tryIt=[{"do": "Put 200 euro of books in the cart, and pay.", "expect": "The total is 190 euro.",
                "page": "discount"},
               {"do": "Put 50 euro of books in the cart.", "expect": "The total stays 50 euro."}],
        differences=[{"moment": "You pay 200 euro", "before": "200 euro", "after": "190 euro", "differs": True,
                      "why": "The shop gives 10 euro off a big order.", "page": "discount"},
                     {"moment": "You pay 50 euro", "before": "50 euro", "after": "50 euro", "differs": False}],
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

    def open(self, width, height, page_id="cover", motion=False, steps=False):
        """Without motion, a click changes the page at once; with it, a view transition runs first. Without steps,
        every page shows all its parts from the start, as after a link to a review point, and Next goes page by page."""
        page = self.browser.new_page(viewport={"width": width, "height": height},
                                     reduced_motion="no-preference" if motion else "reduce")
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: m.type == "error" and errors.append(m.text))
        page.goto(f"{self.url}#{page_id}")
        if not steps:
            page.evaluate("allPages.forEach(p => showAll(p.id))")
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
        self.assertEqual(page.eval_on_selector_all("#map .chip", "cs => cs.length"), 2)

    def test_the_map_draws_a_wire_between_each_two_stops(self):
        page, _ = self.open(1280, 800, "order")
        wire = page.eval_on_selector(".wires path", "p => p.getAttribute('d')")
        self.assertEqual(wire.count("M"), 4)  # five stops, one metro line of four parts

    def test_the_map_puts_the_page_in_focus_and_dims_the_rest(self):
        page, _ = self.open(1280, 800, "discount")
        self.assertEqual(page.eval_on_selector_all("#map .stop.on", "ss => ss.map(s => s.dataset.go)"), ["discount"])
        self.assertTrue(page.eval_on_selector("#map", "m => m.classList.contains('focus')"))
        dot = page.eval_on_selector('#map .stop[data-go="order"]', "s => getComputedStyle(s, '::before').opacity")
        self.assertLess(float(dot), 1)

        cover, _ = self.open(1280, 800, "cover")
        self.assertFalse(cover.eval_on_selector("#map", "m => m.classList.contains('focus')"))

    def test_a_branch_page_keeps_its_fork_in_focus(self):
        page, _ = self.open(1280, 800, "small-1")
        self.assertEqual(page.eval_on_selector_all("#map .chip.on", "cs => cs.length"), 1)
        dot = page.eval_on_selector('#map .stop[data-go="discount"]', "s => getComputedStyle(s, '::before').opacity")
        self.assertEqual(float(dot), 1)

    def test_every_page_leads_back_to_the_cover(self):
        for way in ["#bk .stop[data-go=cover]", "#t"]:
            with self.subTest(way=way):
                page, _ = self.open(1280, 800, "small-1")
                page.click(way)
                self.assertEqual(page.eval_on_selector(".page.on", "p => p.dataset.id"), "cover")

    def test_with_motion_the_cover_map_shrinks_into_the_header_and_the_page_still_changes(self):
        page, errors = self.open(1280, 800, motion=True)
        self.assertEqual(page.eval_on_selector(".cmap", "m => getComputedStyle(m).viewTransitionName"), "journey")
        page.click("#next")
        page.wait_for_function("document.querySelector('.page.on').dataset.id === 'order'")
        self.assertEqual(page.eval_on_selector("header .map", "m => getComputedStyle(m).viewTransitionName"), "journey")
        page.wait_for_timeout(700)
        self.assertEqual(page.eval_on_selector(".wires path", "p => p.getAttribute('d').split('M').length - 1"), 4)
        self.assertEqual(errors, [])

    def test_the_header_map_steps_aside_where_the_page_draws_the_journey_itself(self):
        for page_id, shown in [("cover", False), ("order", True), ("end", False)]:
            with self.subTest(page=page_id):
                page, _ = self.open(1280, 800, page_id)
                self.assertEqual(page.is_visible("header .map"), shown)

    def test_the_theme_toggle_overrides_the_system_and_is_kept_until_it_matches_it_again(self):
        page, errors = self.open(1280, 800)
        bg = lambda: page.evaluate("getComputedStyle(document.body).backgroundColor")
        light = bg()
        page.click("#theme")
        self.assertEqual(page.evaluate("document.documentElement.dataset.theme"), "dark")
        self.assertNotEqual(bg(), light)
        self.assertEqual(page.get_attribute("#theme", "title"), "Switch to light mode")
        page.reload()
        page.wait_for_timeout(100)
        self.assertNotEqual(bg(), light)
        page.click("#theme")
        self.assertEqual(bg(), light)
        self.assertIsNone(page.evaluate("localStorage.getItem('storybook:theme')"))
        self.assertEqual(errors, [])

    def test_the_book_renders_when_the_browser_blocks_storage(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 800}, reduced_motion="reduce")
        self.addCleanup(page.close)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.add_init_script("Object.defineProperty(window, 'localStorage', {get() { throw new DOMException('blocked', 'SecurityError'); }})")
        page.goto(f"{self.url}#discount")
        page.wait_for_timeout(100)
        self.assertEqual(errors, [])
        self.assertTrue(page.inner_text(".page.on h1").strip())
        page.click("#theme")
        page.evaluate("showAll(cur)")
        page.click(".page.on .check button[data-v=ok]")
        self.assertEqual(errors, [])

    def test_a_station_opens_with_the_keyboard_and_arrows_leave_modifier_keys_to_the_browser(self):
        page, errors = self.open(1280, 800, "order")
        page.focus('#map .stop[data-go="discount"]')
        page.keyboard.press("Enter")
        self.assertEqual(page.eval_on_selector(".page.on", "p => p.dataset.id"), "discount")
        self.assertEqual(page.evaluate("document.activeElement.tagName"), "H1")
        page.keyboard.press("Alt+ArrowLeft")
        self.assertEqual(page.eval_on_selector(".page.on", "p => p.dataset.id"), "discount")
        page.keyboard.press("ArrowLeft")
        self.assertEqual(page.eval_on_selector(".page.on", "p => p.dataset.id"), "order")
        self.assertEqual(errors, [])

    def test_on_a_phone_the_cover_draws_the_journey_down_the_page(self):
        page, _ = self.open(375, 812)
        self.assertTrue(page.eval_on_selector(".cmap", "m => m.classList.contains('vert')"))
        self.assertEqual(page.eval_on_selector_all(".cmap a.erow", "rs => rs.map(r => r.dataset.go)"), ["order", "discount", "small-1", "extra", "gift-1"])
        wide, _ = self.open(1280, 800)
        self.assertEqual(wide.eval_on_selector_all(".cmap a.cst", "s => s.length"), 3)

    def test_one_status_code_on_every_page(self):
        page, _ = self.open(1280, 800, "discount")
        tile = lambda: page.eval_on_selector("#map .stop.on .sb", "b => b.getAttribute('aria-label')")
        self.assertEqual(tile(), "to decide")
        page.click(".page.on .check button[data-v=ok]")
        self.assertEqual(page.eval_on_selector(".page.on .check", "c => c.dataset.st"), "holds")
        self.assertEqual(tile(), "holds")
        page.click(".page.on .check button[data-v=ok]")

    def test_a_point_you_say_needs_work_is_no_longer_to_decide(self):
        page, errors = self.open(1280, 800, "discount")
        page.click(".page.on .check button[data-v=fix]")
        self.assertEqual(page.eval_on_selector(".page.on .check", "c => c.dataset.st"), "fix")
        self.assertEqual(page.eval_on_selector("#map .stop.on .sb", "b => b.getAttribute('aria-label')"), "needs work")
        page.click('#bk .stop[data-go="end"]')
        tally = page.inner_text("#tally")
        self.assertIn("1 needs work", tally)
        self.assertIn("0 to decide", tally)
        self.assertEqual(page.eval_on_selector_all("#endmap .epin .sb", "bs => bs.map(b => b.getAttribute('aria-label'))"), ["needs work"])
        self.assertEqual(errors, [])

    def test_a_label_in_a_timeline_stays_inside_the_picture(self):
        page, _ = self.open(1280, 800, "discount")
        crossing = page.evaluate("""[...document.querySelectorAll('#discount .pic svg')].flatMap(svg => {
            const w = svg.viewBox.baseVal.width;
            return [...svg.querySelectorAll('text')].filter(t => { const b = t.getBBox(); return b.x < 0 || b.x + b.width > w; })
              .map(t => t.textContent); })""")
        self.assertEqual(crossing, [])

    def test_branch_chips_from_neighbouring_stations_do_not_overlap(self):
        page, _ = self.open(1280, 800, "order")
        page.wait_for_timeout(100)
        boxes = page.evaluate("""[...document.querySelectorAll('header .cell.branches .chip')]
            .map(c => { const r = c.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })""")
        self.assertEqual(len(boxes), 2)
        (l1, t1, r1, b1), (l2, t2, r2, b2) = boxes
        self.assertTrue(r1 <= l2 or r2 <= l1 or b1 <= t2 or b2 <= t1, boxes)

    def test_the_end_page_says_how_to_try_the_change_by_hand(self):
        page, _ = self.open(1280, 800, "end")
        self.assertEqual(page.eval_on_selector_all("#tryit li .tdo", "ds => ds.map(d => d.textContent)"),
                         ["Put 200 euro of books in the cart, and pay.", "Put 50 euro of books in the cart."])
        self.assertEqual(page.eval_on_selector_all("#tryit li .texp", "es => es.map(e => e.textContent)"),
                         ["The total is 190 euro.", "The total stays 50 euro."])
        page.click("#tryit li a[data-go]")
        self.assertEqual(page.eval_on_selector(".page.on", "p => p.dataset.id"), "discount")

    def test_the_end_page_lists_each_behaviour_difference_with_its_reason(self):
        page, _ = self.open(1280, 800, "end")
        rows = page.eval_on_selector_all("#differences tbody tr", "rs => rs.map(r => [...r.cells].map(c => c.innerText.trim()))")
        self.assertEqual(rows[0][:3], ["You pay 200 euro", "200 euro", "190 euro"])
        self.assertIn("The shop gives 10 euro off a big order.", rows[0][3])
        self.assertEqual(rows[1], ["You pay 50 euro", "50 euro", "50 euro", "no"])
        page.click("#differences tbody tr a[data-go]")
        self.assertEqual(page.eval_on_selector(".page.on", "p => p.dataset.id"), "discount")

    def test_the_cover_gives_the_answer_as_its_headline(self):
        page, _ = self.open(1280, 800)
        self.assertIn("now gets 10 euro off", page.inner_text("h1.answer"))

    def test_the_cover_shows_where_the_change_sits_in_the_plan_and_the_next_step(self):
        page, _ = self.open(1280, 800)
        self.assertEqual(page.eval_on_selector_all(".c-plan .pl", "ps => ps.map(p => [p.className, p.textContent])"),
                         [["pl done", "✓ Prices"], ["pl this", "Discount"], ["pl next", "Coupons"], ["pl later", "+2 more"]])
        self.assertEqual(page.get_attribute(".c-plan .pl.done a", "href"), "https://example.com/1")
        self.assertEqual(page.inner_text(".c-plan .pnext"), "Next step: Coupons, on top of this branch. Builds on prices.")


    # --- code that is easy to read

    def open_code(self, page_id, width=1280, height=800):
        page, errors = self.open(width, height, page_id)
        page.eval_on_selector(".page.on details.f-code", "d => d.open = true")
        return page, errors

    def test_code_has_syntax_colours_and_marks_the_words_that_changed(self):
        page, errors = self.open_code("order")

        self.assertEqual(page.eval_on_selector_all(".page.on .p-add .wd", "ws => ws.map(w => w.textContent).join('')"), "-discount(price)}")  # git also counts the brace below as new
        self.assertGreater(page.locator(".page.on .code .x-kw").count(), 0)
        self.assertEqual(page.locator(".page.on .p-del .wd").count(), 0)  # "return price;" keeps every word
        self.assertEqual(errors, [])

    def test_the_lines_around_a_piece_are_folded_and_open_10_at_a_time(self):
        page, _ = self.open_code("discount")
        up = ".page.on .around[data-kind=up]"

        self.assertEqual(page.locator(f"{up} .cl:visible").count(), 0)
        self.assertEqual(page.inner_text(f"{up} .more"), "↑ 10 more lines")
        page.click(f"{up} .more")
        self.assertEqual(page.locator(f"{up} .cl:visible").count(), 10)
        self.assertEqual(page.locator(f"{up} .more").count(), 0)
        self.assertEqual(page.inner_text(".page.on .around[data-kind=down] .more"), "↓ 5 more lines")

    def test_next_pieces_of_one_file_show_as_one_piece_with_the_lines_between_folded(self):
        page, _ = self.open_code("extra")

        self.assertEqual(page.locator(".page.on .f-code .code").count(), 1)
        self.assertEqual(page.locator(".page.on .f-code .code .rows").count(), 2)
        self.assertEqual(page.inner_text(".page.on .around[data-kind=gap] .more"), "⋯ 5 lines")

    def test_a_long_line_wraps_inside_the_piece(self):
        page, _ = self.open_code("order", 375, 812)

        widths = page.eval_on_selector_all(".page.on .code", "cs => cs.map(c => c.scrollWidth - c.clientWidth)")
        self.assertEqual(widths, [0] * len(widths))

    def test_the_page_title_gets_no_focus_ring_when_the_book_moves_focus_to_it(self):
        page, _ = self.open(1280, 800, "order")
        page.keyboard.press("ArrowRight")

        self.assertEqual(page.evaluate("document.activeElement.tagName"), "H1")
        self.assertEqual(page.evaluate("getComputedStyle(document.activeElement).outlineStyle"), "none")

    # --- Before / Diff / Now

    def test_a_piece_shows_its_diff_and_folds_a_side_away_for_before_and_now(self):
        page, errors = self.open_code("order")
        code = ".page.on .f-code .code"
        heights = lambda side: page.eval_on_selector_all(f"{code} .rows .{side}", "rs => rs.map(r => r.getBoundingClientRect().height)")
        pressed = lambda: page.eval_on_selector_all(f"{code} .views button", "bs => bs.map(b => b.getAttribute('aria-pressed'))")

        self.assertEqual(page.eval_on_selector_all(f"{code} .views button", "bs => bs.map(b => b.textContent)"), ["Before", "Diff", "Now"])
        self.assertEqual(pressed(), ["false", "true", "false"])
        page.click(f"{code} .views [data-view=before]")
        self.assertEqual(set(heights("p-add")), {0})
        self.assertNotIn(0, heights("p-del"))
        page.click(f"{code} .views [data-view=after]")
        self.assertEqual(pressed(), ["false", "false", "true"])
        self.assertEqual(set(heights("p-del")), {0})
        self.assertNotIn(0, heights("p-add"))
        self.assertEqual(errors, [])

    def test_between_before_and_now_the_words_slide_and_nothing_plays_on_its_own(self):
        page, errors = self.open(1280, 800, "order", motion=True)
        page.eval_on_selector(".page.on details.f-code", "d => d.open = true")
        code = ".page.on .f-code .code"

        self.assertEqual(page.locator(".code.sliding").count(), 0)
        page.click(f"{code} .views [data-view=before]")
        self.assertEqual(page.locator(".code.sliding").count(), 0)  # from Diff, a side folds; nothing slides
        page.wait_for_timeout(400)
        page.click(f"{code} .views [data-view=after]")
        self.assertEqual(page.locator(".code.sliding").count(), 1)
        page.wait_for_timeout(700)
        self.assertEqual(page.locator(".code.sliding, .code .ghost").count(), 0)
        self.assertEqual(errors, [])

    def test_with_reduced_motion_the_words_do_not_slide(self):
        page, _ = self.open_code("order")
        code = ".page.on .f-code .code"

        page.click(f"{code} .views [data-view=before]")
        page.click(f"{code} .views [data-view=after]")
        self.assertEqual(page.locator(".code.sliding").count(), 0)
        self.assertEqual(page.get_attribute(code, "data-view"), "after")


    # --- steps

    SHOWN = """() => [...document.querySelectorAll('.page.on > details, .page.on .pts > .check, .page.on .f-code > .code')]
        .filter(e => e.offsetParent).map(e => e.classList.contains('code') ? 'code' : e.className.replace('sec ', '').split(' ')[0])"""

    PARTS = "() => document.querySelector('#rail .cur').getAttribute('aria-label').split(', ').pop()"

    def test_space_shows_a_journey_page_one_part_at_a_time_and_opens_each_fold(self):
        page, errors = self.open(1280, 800, "discount", steps=True)
        seen = [page.evaluate(self.SHOWN)]
        self.assertEqual(page.evaluate(self.PARTS), "part 1 of 5")
        for _ in range(4):
            page.keyboard.press(" ")
            seen.append(page.evaluate(self.SHOWN))

        self.assertEqual(seen[0], [])
        self.assertEqual([s for s in seen[-1] if s not in ("f-code", "pts")], ["code", "f-why", "tests", "check"])
        self.assertEqual(page.eval_on_selector_all(".page.on > details", "ds => ds.map(d => d.open)"), [True] * 4)
        self.assertEqual(page.eval_on_selector(".page.on", "p => p.dataset.id"), "discount")
        self.assertEqual(errors, [])

    def test_next_space_and_the_right_arrow_are_one_way_forward_part_by_part_then_page_by_page(self):
        page, _ = self.open(1280, 800, "order", steps=True)
        self.assertEqual(page.get_attribute("#next", "title"), "Next: Show me the code")
        page.click("#next")
        page.keyboard.press("ArrowRight")
        self.assertEqual(page.evaluate(self.PARTS), "part 3 of 3")
        self.assertEqual(page.get_attribute("#next", "title"), "Next page: The order gets 10 euro off")
        page.keyboard.press(" ")
        self.assertEqual(page.eval_on_selector(".page.on", "p => p.dataset.id"), "discount")

    def test_every_section_is_a_tinted_fold_with_one_title_size(self):
        page, errors = self.open(1280, 800, "discount")
        self.assertEqual(page.query_selector_all(".page.on details.users"), [])  # nobody else uses these names
        self.assertEqual(page.inner_text(".page.on .pts > summary"), "Review points· 1")
        page.click('#bk .stop[data-go="end"]')
        secs = ".page.on > .sec"
        self.assertEqual(page.eval_on_selector_all(secs, "ss => ss.map(s => [s.tagName, s.open, s.querySelector(':scope > summary').textContent])"),
                         [["DETAILS", True, "The whole journey"], ["DETAILS", True, "Before and after"], ["DETAILS", True, "Try it yourself"]])
        sizes = page.eval_on_selector_all(".sec > summary", "ss => [...new Set(ss.map(s => getComputedStyle(s).fontSize))]")
        self.assertEqual(sizes, ["15px"])
        page.click("#tryit > summary")
        self.assertFalse(page.eval_on_selector("#tryit", "d => d.open"))
        self.assertEqual(errors, [])

    def test_space_steps_from_the_summary_of_a_fold_and_scrolls_once_there_is_nowhere_to_go(self):
        page, _ = self.open(1280, 800, "discount", steps=True)
        page.keyboard.press(" ")
        page.focus(".page.on details.f-code > summary")
        page.keyboard.press(" ")
        self.assertEqual(page.evaluate(self.PARTS), "part 3 of 5")
        self.assertTrue(page.eval_on_selector(".page.on details.f-code", "d => d.open"))

        page, _ = self.open(1280, 800, "end")
        page.evaluate("window.scrollTo(0, 0); document.activeElement.blur()")
        page.keyboard.press(" ")
        page.wait_for_timeout(100)
        self.assertGreater(page.evaluate("window.scrollY"), 0)

    def test_a_page_keeps_what_it_showed_while_the_book_is_open(self):
        page, _ = self.open(1280, 800, "discount", steps=True)
        page.keyboard.press(" ")
        page.keyboard.press(" ")
        page.click('#bk .stop[data-go="end"]')
        page.click("#prev")
        page.click("#rail [data-go=discount]")
        self.assertEqual(page.evaluate(self.PARTS), "part 3 of 5")
        self.assertEqual(page.query_selector_all("#mode"), [])  # step by step is the only way to read

    def test_the_rail_has_one_segment_per_page_and_one_tick_per_part(self):
        page, _ = self.open(1280, 800, "discount", steps=True)
        self.assertEqual(page.eval_on_selector_all("#rail button", "bs => bs.map(b => [b.dataset.go, b.children.length])"),
                         [["cover", 1], ["order", 3], ["discount", 5], ["extra", 2], ["behind", 1], ["end", 1]])
        page.click("#rail [data-go=extra]")
        self.assertEqual(page.eval_on_selector(".page.on", "p => p.dataset.id"), "extra")

if __name__ == "__main__":
    unittest.main()


@unittest.skipIf(sync_playwright is None, "needs Playwright: pip install playwright && python -m playwright install chromium")
class LinesBrowserTest(unittest.TestCase):
    """A change with two journeys that never meet: two lines, side by side on one map."""
    @classmethod
    def setUpClass(cls):
        repo = cls.repo = GitSandbox()
        repo.write(ORDER, ORDER_BASE)
        repo.write(ORDER_TEST, TEST_BASE)
        base = repo.commit("base")
        repo.write(ORDER, ORDER_NOW)
        repo.write(ORDER_TEST, TEST_NOW)
        repo.gather("--base", base)
        repo.write_book(lines_book())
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

    open = BrowserTest.open

    def test_every_page_renders_without_errors_at_every_size(self):
        for w, h in SIZES:
            page, errors = self.open(w, h)
            for pid in page.eval_on_selector_all(".page", "ps => ps.map(p => p.dataset.id)"):
                page.evaluate(f"location.hash = '{pid}'")
                page.wait_for_timeout(30)
            self.assertEqual(errors, [], f"{w}x{h}")
            self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), w, f"{w}x{h}")

    def test_the_cover_gives_each_line_its_answer_and_its_heart(self):
        page, _ = self.open(1280, 800)
        self.assertEqual(page.eval_on_selector_all(".c-lines li", "ls => ls.map(l => l.textContent)"),
                         ["The discount An order above 100 euro gets 10 euro off.", "The magic number An order can now say 42."])
        self.assertEqual(page.eval_on_selector_all(".c-foot .heartbtn", "bs => bs.map(b => b.dataset.go)"), ["discount", "extra"])

    def test_the_cover_map_draws_each_line_as_its_own_track(self):
        page, _ = self.open(1280, 800)
        track = page.get_attribute(".cmap svg path[stroke-width='9']", "d")
        self.assertEqual(track.count("M"), 2)
        self.assertEqual(page.eval_on_selector_all(".cmap svg text.nm", "ts => ts.map(t => t.textContent).slice(0, 2)"),
                         ["The discount", "The magic number"])

    def test_a_line_name_is_never_cut_off_by_the_edge_of_the_map(self):
        for w in (800, 1280):
            page, _ = self.open(w, 800)
            cut = page.evaluate("""(() => { const svg = document.querySelector('.cmap svg'), w = svg.viewBox.baseVal.width;
                return [...svg.querySelectorAll('text.nm')].filter(t => { const b = t.getBBox(); return b.x < 0 || b.x + b.width > w; })
                  .map(t => t.textContent); })()""")
            self.assertEqual(cut, [], f"{w}px")

    def test_the_header_map_leaves_a_gap_between_lines_and_draws_no_wire_across_it(self):
        page, _ = self.open(1280, 800, "discount")
        page.wait_for_timeout(100)
        self.assertEqual(page.eval_on_selector_all("#map .cell.line-start", "cs => cs.map(c => c.dataset.i)"), ["3"])
        gap = page.evaluate("""(() => { const box = i => document.querySelector(`#map .cell[data-i="${i}"] .stop`).getBoundingClientRect();
            const d = document.querySelector('#map .wires path').getAttribute('d');
            return d.split('M').filter(Boolean).some(seg => { const x = parseFloat(seg); return x >= box(2).right - 1 && x < box(3).left; }); })()""")
        self.assertFalse(gap)

    def test_a_page_names_its_line(self):
        page, _ = self.open(1280, 800, "extra")
        self.assertEqual(page.text_content('.page[data-id="extra"] .kick .lname'), "The magic number")
        # it fits its own box, and runs into nothing beside it
        self.assertTrue(page.eval_on_selector('.page[data-id="extra"] .kick .lname', "e => e.scrollWidth <= e.clientWidth + 1"))

    def test_a_book_without_a_plan_shows_no_plan_on_the_cover(self):
        page, _ = self.open(1280, 800)
        self.assertEqual(page.eval_on_selector_all(".c-plan", "ps => ps.length"), 0)

    def test_the_end_page_tells_each_line_under_its_own_heading(self):
        page, _ = self.open(1280, 800, "end")
        self.assertEqual(page.eval_on_selector_all("#endmap .eline b", "bs => bs.map(b => b.textContent)"),
                         ["The discount", "The magic number"])

    def test_a_book_without_scenarios_to_try_shows_none_on_the_end_page(self):
        page, _ = self.open(1280, 800, "end")
        self.assertEqual(page.query_selector_all("#tryit"), [])

    def test_a_book_without_differences_shows_no_table_on_the_end_page(self):
        page, _ = self.open(1280, 800, "end")
        self.assertEqual(page.query_selector_all("#differences"), [])



@unittest.skipIf(sync_playwright is None, "needs Playwright: pip install playwright && python -m playwright install chromium")
class NewsBrowserTest(unittest.TestCase):
    """A change that adds things with long names: the "New in this book" page lists them."""
    NAMES = ["KandidaatVacatureKoppeling.verbergOfAnnuleerAdviesAanvraag",
             "AlsWerkgeverAdviesAanvraagVerdwijntBijDepublicatieIT",
             "/rest/api/internal/v1/adviezen/geannuleerd", "short"]

    @classmethod
    def setUpClass(cls):
        repo = cls.repo = GitSandbox()
        repo.write(ORDER, ORDER_BASE)
        repo.write(ORDER_TEST, TEST_BASE)
        base = repo.commit("base")
        repo.write(ORDER, ORDER_NOW)
        repo.write(ORDER_TEST, TEST_NOW)
        repo.gather("--base", base)
        repo.write_book({**full_book(), "news": [
            {"name": n, "kind": "new", "text": "Hides the link and says if anything changed.", "page": "discount"}
            for n in cls.NAMES]})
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

    open = BrowserTest.open

    def test_a_long_name_stays_inside_its_box_at_every_size(self):
        for width, height in SIZES:
            with self.subTest(size=f"{width}x{height}"):
                page, errors = self.open(width, height, "new")
                spill = page.eval_on_selector_all('.page[data-id="new"] .grp', """gs => gs.map(g => {
                    const box = g.getBoundingClientRect();
                    return Math.max(0, ...[...g.querySelectorAll('*')].map(e => e.getBoundingClientRect().right - box.right));
                })""")
                self.assertEqual(spill, [0] * len(self.NAMES))
                self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                self.assertEqual(errors, [])

    def test_a_long_name_breaks_at_a_dot_or_a_slash_and_reads_the_same(self):
        page, _ = self.open(375, 812, "new")
        names = page.eval_on_selector_all('.page[data-id="new"] .grp code', "cs => cs.map(c => c.textContent)")
        self.assertEqual(names, self.NAMES)
        self.assertGreater(page.locator('.page[data-id="new"] .grp code wbr').count(), 0)


@unittest.skipIf(sync_playwright is None, "needs Playwright: pip install playwright && python -m playwright install chromium")
class DutchBrowserTest(unittest.TestCase):
    """A book written in Dutch: the page's own words are Dutch too."""
    ENGLISH = ["Next", "Back", "to decide", "to check", "Why like this", "How is it tested", "Show me the code",
               "Behind the scenes", "The end", "Try it yourself", "Before and after", "Differs?", "Other paths", "the heart", "claim, not proven", "Who else uses this", "Cover", "Holds", "Needs work",
               "Where in the plan", "Next step", "Builds on", "more"]

    @classmethod
    def setUpClass(cls):
        repo = cls.repo = GitSandbox()
        repo.write(ORDER, ORDER_BASE)
        repo.write(ORDER_TEST, TEST_BASE)
        base = repo.commit("base")
        repo.write(ORDER, ORDER_NOW)
        repo.write(ORDER_TEST, TEST_NOW)
        repo.gather("--base", base)
        repo.write_book({**full_book(), "lang": "nl"})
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

    def test_every_page_has_its_own_words_in_dutch(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 800}, reduced_motion="reduce")
        self.addCleanup(page.close)
        page.goto(f"{self.url}#cover")
        self.assertEqual(page.evaluate("document.documentElement.lang"), "nl")
        self.assertEqual(page.inner_text("#next"), "Verder →")
        for page_id in ["cover", "order", "discount", "small-1", "behind", "end"]:
            with self.subTest(page=page_id):
                page.goto(f"{self.url}#{page_id}")
                page.wait_for_timeout(50)
                text = page.inner_text("body")
                for word in ["Show all", "Space next"]:
                    self.assertNotIn(word, text)
                page.evaluate("showAll(cur)")
                page.evaluate("document.querySelectorAll('.page.on details').forEach(d => d.open = true)")
                text = page.inner_text("body")
                for word in self.ENGLISH:
                    self.assertNotIn(word, text)

    def test_a_point_marked_moet_anders_shows_so_on_the_end_page(self):
        page = self.browser.new_page(viewport={"width": 1280, "height": 800}, reduced_motion="reduce")
        self.addCleanup(page.close)
        page.goto(f"{self.url}#discount")
        page.evaluate("showAll(cur)")
        page.click(".page.on .check button[data-v=fix]")
        page.click('#bk .stop[data-go="end"]')
        tally = page.inner_text("#tally")
        self.assertIn("1 moet anders", tally)
        self.assertIn("0 te beslissen", tally)
