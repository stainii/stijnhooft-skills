import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import SCRIPTS, GitSandbox

ORDER = "src/app/Order.java"
ORDER_TEST = "src/test/app/OrderTest.java"

ORDER_BASE = """package app;

public class Order {
    public int total(int price) {
        return price;
    }
}
"""
ORDER_NOW = """package app;

import java.util.List;

public class Order {
    public int total(int price) {
        return price - discount(price);
    }

    int discount(int price) {
        return price > 100 ? 10 : 0;
    }

    int unexplained() {
        return 42;
    }
}
"""
TEST_BASE = """package app;

class OrderTest {
    @Test
    void totalIsThePrice() {
        assertEquals(50, new Order().total(50));
    }

    @Test
    void zeroIsFree() {
        assertEquals(0, new Order().total(0));
    }
}
"""
TEST_NOW = """package app;

class OrderTest {
    @Test
    void totalIsThePrice() {
        assertEquals(50, new Order().total(50));
    }

    @Test
    void zeroIsFree() {
        assertEquals(0, new Order().total(0));
        assertEquals(0, new Order().discount(0));
    }

    @Test
    void aBigOrderGetsADiscount() {
        assertEquals(190, new Order().total(200));
        assertEquals(10, new Order().discount(200));
    }
}
"""


TESTS = {"name": "Tests", "match": ["src/test/**"], "text": "On the page they prove."}
MAGIC = {"name": "Magic", "match": [f"{ORDER}:14-16"], "text": "A number for later."}


def said(*refs):
    """Pieces of code, each with what it does: a book needs both."""
    return [{"at": r, "does": f"Shows {r.rsplit('/', 1)[-1]}."} for r in refs]


def book(**overrides):
    data = {
        "title": "T-1 · Discount", "why": "conversation",
        "cover": {"title": "Big orders cost too much", "text": "A customer paid full price for 200 euro."},
        "heart": "discount",
        "journey": [
            {"id": "order", "g": "When", "label": "You order", "title": "You order for 200 euro",
             "code": said(f"{ORDER}:6-8"), "symbols": ["total"]},
            {"grey": "Checkout", "at": f"{ORDER}:5-5"},
            {"id": "discount", "g": "Then", "label": "Discount", "title": "The order gets 10 euro off",
             "code": said(f"{ORDER}:10-12"), "symbols": ["discount"],
             "why": [{"title": "A fixed amount.", "text": "The shop asked for it.", "from": "you", "proof": f"{ORDER_TEST}:16-20"}],
             "checks": [{"id": "edge", "sev": "med", "kind": "assumption", "title": "Is 100 euro itself a big order?",
                         "ask": "Your decision: keep > 100, or use >= 100?"}]},
        ],
        "groups": copy.deepcopy([TESTS, MAGIC]),
        "retell": "You order for 200 euro. The order gets 10 euro off.",
    }
    data.update(overrides)
    return data


def lines_book(**overrides):
    """A change with two journeys that never meet: the discount, and a method of its own."""
    one = book()
    data = {k: v for k, v in one.items() if k not in ("heart", "journey")}
    data["lines"] = [
        {"id": "deal", "name": "The discount", "answer": "An order above 100 euro gets 10 euro off.",
         "heart": "discount", "journey": one["journey"]},
        {"id": "side", "name": "The magic number", "answer": "An order can now say 42.", "heart": "extra",
         "journey": [{"id": "extra", "g": "When", "label": "Magic", "title": "The order says 42",
                      "code": said(f"{ORDER}:14-16")}]},
    ]
    data["retell"] = "You order for 200 euro. You get 10 euro off. The order also says 42."
    data.update(overrides)
    return data


def page_data(repo, book_dir="books/b"):
    html = (repo.root / f"{book_dir}.html").read_text(encoding="utf-8")
    m = re.search(r'<script id="book-data" type="application/json">(.*?)</script>', html, re.S)
    return json.loads(m.group(1))


class StorybookTest(unittest.TestCase):
    def setUp(self):
        self.repo = GitSandbox()
        self.repo.write(ORDER, ORDER_BASE)
        self.repo.write(ORDER_TEST, TEST_BASE)
        self.repo.write("src/app/Report.java", "class Report { int x = new Order().discount(1); }\n")
        self.base = self.repo.commit("base")
        self.repo.write(ORDER, ORDER_NOW)
        self.repo.write(ORDER_TEST, TEST_NOW)

    def tearDown(self):
        self.repo.close()

    def build(self, data):
        self.repo.gather("--base", self.base)
        self.repo.write_book(data)
        return self.repo.build()

    def assertProblem(self, result, text):
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(text, result.stdout)

    def assertBuilds(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    # --- the book as a whole

    def test_a_complete_book_renders_one_page_with_its_data(self):
        r = self.build(book())

        self.assertBuilds(r)
        self.assertEqual(page_data(self.repo)["title"], "T-1 · Discount")

    def test_a_second_build_does_not_count_the_first_builds_output_as_changed(self):
        self.build(book())

        self.assertBuilds(self.repo.build())

    def test_a_changed_file_that_no_page_shows_and_no_group_explains_stops_the_build(self):
        self.repo.write("src/app/Coupon.java", "class Coupon {}\n")

        r = self.build(book())

        self.assertProblem(r, "src/app/Coupon.java: changed, but no page shows it and no group explains it")

    def test_two_pieces_of_one_page_that_share_lines_stop_the_build(self):
        data = book()
        data["journey"][0]["code"] = said(f"{ORDER}:6-12", f"{ORDER}:10-12")  # 10-12 would show twice

        r = self.build(data)

        self.assertProblem(r, f"page order: {ORDER}:6-12 and {ORDER}:10-12 share lines 10-12: show each line once")

    def test_two_pieces_of_one_page_next_to_each_other_build(self):
        data = book()
        data["journey"][0]["code"] = said(f"{ORDER}:6-8", f"{ORDER}:9-12")

        r = self.build(data)

        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_page_code_in_a_changed_file_that_holds_none_of_its_changed_lines_stops_the_build(self):
        data = book()
        data["journey"][0]["code"] = said(f"{ORDER}:1-4")  # only the package and a changed import: a guessed range

        r = self.build(data)

        self.assertProblem(r, f"page order: {ORDER}:1-4 contains no changed line: its change is at 7-15")

    def test_page_code_may_show_unchanged_context_beside_a_change(self):
        data = book()
        data["journey"][0]["code"] = said(f"{ORDER}:1-4", f"{ORDER}:6-8")

        self.assertBuilds(self.build(data))

    def test_a_test_nobody_committed_yet_is_found(self):
        self.repo.write("src/test/app/NewTest.java", "class NewTest {\n    void discountIsTen() {\n"
                                                      "        assertEquals(10, new Order().discount(200));\n    }\n}\n")

        self.assertBuilds(self.build(book()))

        names = [t["name"] for t in page_data(self.repo)["extra"]["discount"]["tests"]]
        self.assertIn("Discount is ten", names)

    def test_a_missing_field_stops_the_build(self):
        data = book()
        del data["retell"]

        self.assertProblem(self.build(data), "book.json: missing retell")

    def test_an_id_used_twice_stops_the_build(self):
        data = book()
        data["journey"][2]["checks"][0]["id"] = "order"

        self.assertProblem(self.build(data), "id 'order' is used twice")

    # --- a change with more than one journey

    def test_lines_are_one_journey_end_to_end_and_say_where_each_starts(self):
        self.assertBuilds(self.build(lines_book()))
        data = page_data(self.repo)
        self.assertEqual([s.get("id") or s.get("grey") for s in data["journey"]], ["order", "Checkout", "discount", "extra"])
        self.assertEqual([(l["id"], l["heart"], l["from"], l["to"]) for l in data["lines"]],
                         [("deal", "discount", 0, 3), ("side", "extra", 3, 4)])
        self.assertTrue(data["multi"])

    def test_a_book_with_one_journey_is_one_line(self):
        self.assertBuilds(self.build(book()))
        data = page_data(self.repo)
        self.assertFalse(data["multi"])
        self.assertEqual([(l["heart"], l["from"], l["to"]) for l in data["lines"]], [("discount", 0, 3)])

    def test_a_line_whose_heart_is_on_another_line_stops_the_build(self):
        data = lines_book()
        data["lines"][1]["heart"] = "discount"
        self.assertProblem(self.build(data), "line side: heart 'discount' is not a page of this line")

    def test_a_branch_that_forks_from_another_line_stops_the_build(self):
        data = lines_book()
        data["lines"][1]["branches"] = [{"id": "b", "from": "discount", "label": "Elsewhere",
                                         "pages": [{"id": "b-1", "g": "Given", "label": "B", "title": "B", "code": said(f"{ORDER}:14-16")}]}]
        self.assertProblem(self.build(data), "branch b: forks from 'discount', which is not on line side")

    def test_three_lines_ask_whether_to_split_the_change(self):
        data = lines_book()
        data["lines"].append({"id": "third", "name": "A third", "answer": "It totals.", "heart": "again",
                              "journey": [{"id": "again", "g": "When", "label": "Total", "title": "Total",
                                           "code": said(f"{ORDER}:6-8")}]})
        self.assertProblem(self.build(data), 'lines: 3 journeys that do not meet: add a review point of kind "split"')

        data["lines"][2]["journey"][0]["checks"] = [{"id": "split", "sev": "med", "kind": "split",
                                                     "title": "Is this three changes?", "ask": "Your decision: split it, or keep one PR?"}]
        self.assertBuilds(self.build(data))

    def test_one_line_is_a_journey_not_lines(self):
        data = lines_book()
        data["lines"] = data["lines"][:1]
        self.assertProblem(self.build(data), "lines: only one line: write heart and journey instead")

    def test_an_id_of_the_books_own_pages_stops_the_build(self):
        data = book()
        data["journey"][2]["checks"][0]["id"] = "cover"

        self.assertProblem(self.build(data), "id 'cover' is the book's own page: pick another id")

    def test_the_heart_must_be_a_page(self):
        self.assertProblem(self.build(book(heart="nowhere")), "heart: 'nowhere' is not a page")

    def test_a_reference_past_the_end_of_its_file_stops_the_build(self):
        data = book()
        data["journey"][0]["code"] = said(f"{ORDER}:6-99")

        self.assertProblem(self.build(data), f"{ORDER} has 17 lines, not 99")

    def test_a_why_without_proof_or_claim_mark_stops_the_build(self):
        data = book()
        del data["journey"][2]["why"][0]["proof"]

        self.assertProblem(self.build(data), "give its proof, or mark it \"claim\": true")

    def test_a_why_marked_as_a_claim_builds(self):
        data = book()
        why = data["journey"][2]["why"][0]
        del why["proof"]
        why["claim"] = True

        self.assertBuilds(self.build(data))

    def test_a_review_point_needs_the_reviewers_decision_unless_it_holds(self):
        data = book()
        check = data["journey"][2]["checks"][0]
        del check["ask"]
        self.assertProblem(self.build(data), "check edge: no ask")

        check["sev"] = "ok"
        self.assertBuilds(self.build(data))

    def test_a_retell_longer_than_four_sentences_stops_the_build(self):
        self.assertProblem(self.build(book(retell="One. Two. Three. Four. Five.")), "retell: more than four sentences")

    def test_a_language_the_page_has_no_words_for_stops_the_build(self):
        self.assertProblem(self.build(book(lang="fr")), "lang: 'fr': use one of en, nl")

    def test_a_dutch_book_builds_and_tells_the_page_its_language(self):
        self.assertBuilds(self.build(book(lang="nl")))
        self.assertEqual(page_data(self.repo)["lang"], "nl")

    def test_a_scenario_to_try_by_hand_needs_what_to_do_and_what_to_expect(self):
        r = self.build(book(tryIt=[{"do": "Order for 200 euro."}]))

        self.assertProblem(r, "tryIt 1: no expect: say what the reviewer sees")

    def test_a_scenario_to_try_by_hand_starts_on_a_page_that_exists(self):
        r = self.build(book(tryIt=[{"do": "Order for 200 euro.", "expect": "You pay 190 euro.", "page": "nowhere"}]))

        self.assertProblem(r, "tryIt 1: page 'nowhere' is not a page")

    def test_a_behaviour_difference_needs_its_reason(self):
        r = self.build(book(differences=[{"moment": "Checkout", "before": "You pay 200 euro.",
                                          "after": "You pay 190 euro.", "differs": True, "page": "discount"}]))

        self.assertProblem(r, "differences 1: differs, but no why: say why the behaviour changed")

    def test_a_behaviour_difference_names_the_page_where_it_happens(self):
        r = self.build(book(differences=[{"moment": "Checkout", "before": "You pay 200 euro.",
                                          "after": "You pay 190 euro.", "differs": True, "why": "A big order saves."}]))

        self.assertProblem(r, "differences 1: differs, but no page: name the page where it happens")

    def test_a_behaviour_difference_happens_on_a_page_that_exists(self):
        r = self.build(book(differences=[{"moment": "Checkout", "before": "You pay 200 euro.", "after": "You pay 190 euro.",
                                          "differs": True, "why": "A big order saves.", "page": "nowhere"}]))

        self.assertProblem(r, "differences 1: page 'nowhere' is not a page")

    def test_a_behaviour_difference_says_yes_or_no_with_true_or_false(self):
        r = self.build(book(differences=[{"moment": "A small order", "before": "You pay 50 euro.",
                                          "after": "You pay 50 euro.", "differs": "no"}]))

        self.assertProblem(r, "differences 1: differs 'no': use true or false")

    def test_a_behaviour_difference_needs_its_moment_before_and_after(self):
        r = self.build(book(differences=[{"moment": "A small order", "differs": False}]))

        self.assertProblem(r, "differences 1: no before: say what happened on the target branch")
        self.assertProblem(r, "differences 1: no after: say what happens after this change")

    def test_a_moment_that_stays_the_same_needs_no_reason(self):
        self.assertBuilds(self.build(book(differences=[{"moment": "A small order", "before": "You pay 50 euro.",
                                                        "after": "You pay 50 euro.", "differs": False}])))

    def test_a_branch_must_fork_from_a_page(self):
        branch = {"id": "b", "from": "nowhere", "label": "Small order", "pages": [
            {"id": "small", "g": "When", "label": "Small", "title": "A small order", "code": said(f"{ORDER}:11-11")}]}

        self.assertProblem(self.build(book(branches=[branch])), "branch b: from 'nowhere', which is not a page")

    def test_a_long_sentence_is_a_note_not_a_problem(self):
        data = book()
        data["journey"][0]["sub"] = " ".join(["word"] * 30) + "."

        r = self.build(data)

        self.assertBuilds(r)
        self.assertIn("note: page order: a sentence of 30 words", r.stdout)

    def test_a_gone_stop_must_name_a_changed_or_deleted_file(self):
        data = book()
        data["journey"].insert(1, {"gone": "Old check", "was": "src/app/Nowhere.java"})

        self.assertProblem(self.build(data), "gone stop 'Old check': was 'src/app/Nowhere.java', which is not a changed")

    def test_a_branch_can_name_the_stops_it_no_longer_passes(self):
        data = book(branches=[{"id": "small", "from": "order", "label": "A small order",
                               "gone": [{"gone": "Old rule", "was": ORDER}],
                               "pages": [{"id": "small-order", "g": "When", "label": "Small", "title": "A small order",
                                          "code": said(f"{ORDER}:6-8")}]}])

        self.assertBuilds(self.build(data))
        html = (self.repo.root / "books/b.html").read_text(encoding="utf-8")
        self.assertIn("This path no longer passes", html)

    def test_a_branchs_gone_stop_must_name_a_changed_or_deleted_file(self):
        data = book(branches=[{"id": "small", "from": "order", "label": "A small order",
                               "gone": [{"gone": "Old rule", "was": "src/app/Nowhere.java"}],
                               "pages": [{"id": "small-order", "g": "When", "label": "Small", "title": "A small order",
                                          "code": said(f"{ORDER}:6-8")}]}])

        self.assertProblem(self.build(data), "gone stop 'Old rule': was 'src/app/Nowhere.java'")

    def test_a_cover_answer_longer_than_one_sentence_is_a_note(self):
        cover = {"title": "t", "text": "t", "answer": "Big orders get 10 euro off. Small ones do not."}

        r = self.build(book(cover=cover))

        self.assertBuilds(r)
        self.assertIn("note: cover: the answer has more than one sentence", r.stdout)

    # --- where the change sits in the plan

    def test_a_plan_reaches_the_page(self):
        plan = {"items": [{"name": "Prices", "state": "done"}, {"name": "Discount", "state": "this"},
                          {"name": "Coupons", "state": "next"}], "next": "Coupons, on top of this branch."}

        self.assertBuilds(self.build(book(plan=plan)))
        self.assertEqual(page_data(self.repo)["plan"], plan)

    def test_a_plan_must_mark_exactly_one_item_as_this_change(self):
        for states in (["done", "next"], ["this", "this"]):
            with self.subTest(states=states):
                plan = {"items": [{"name": f"Step {i}", "state": s} for i, s in enumerate(states)]}
                self.assertProblem(self.build(book(plan=plan)), 'plan: mark exactly one item "state": "this"')

    def test_a_plan_item_with_an_unknown_state_stops_the_build(self):
        plan = {"items": [{"name": "Discount", "state": "this"}, {"name": "Coupons", "state": "soon"}]}

        self.assertProblem(self.build(book(plan=plan)),
                           "plan item 'Coupons': state 'soon': use one of done, this, next, later")

    def test_a_plan_item_without_a_name_stops_the_build(self):
        plan = {"items": [{"name": "Discount", "state": "this"}, {"state": "next"}]}

        self.assertProblem(self.build(book(plan=plan)), "plan item: no name")

    def test_a_plan_link_must_be_a_web_address(self):
        plan = {"items": [{"name": "Discount", "state": "this", "link": "javascript:alert(1)"}]}

        self.assertProblem(self.build(book(plan=plan)), "plan item 'Discount': link 'javascript:alert(1)': give an http(s) address")

    # --- the journey map

    def test_each_stop_gets_a_lane_guessed_from_its_path_unless_the_book_names_it(self):
        self.repo.write("src/app/api/OrderController.java", "class OrderController {}\n")
        data = book(groups=[{"name": "Rest", "match": ["src/test/**", "src/app/api/**"], "text": "t"}, MAGIC])
        data["journey"][1]["at"] = "src/app/api/OrderController.java:1"
        data["journey"][2]["layer"] = "Shop"
        self.assertBuilds(self.build(data))

        self.assertEqual([lane["layer"] for lane in page_data(self.repo)["lanes"]], ["Other", "API", "Shop"])

    def test_a_guessed_lane_is_the_repos_own_folder_name_closest_to_the_file(self):
        sys.path.insert(0, str(SCRIPTS))
        from book import guess_layer

        self.assertEqual(guess_layer("task/repository/TaskQueries.java"), "Repository")
        self.assertEqual(guess_layer("app/domain/services/x/Clock.java"), "Services")
        self.assertEqual(guess_layer("src/api/orders.ts"), "API")
        self.assertEqual(guess_layer("db/V12__closed_on.sql"), "DB")
        self.assertEqual(guess_layer("src/app/OrderController.java"), "API")  # no layer folder: the fixed list

    def test_each_stop_is_marked_by_what_the_change_did_to_it(self):
        self.repo.write("src/app/Coupon.java", "class Coupon {\n  int off() { return 5; }\n}\n")
        data = book()
        data["journey"].append({"id": "coupon", "g": "Then", "label": "Coupon", "title": "A coupon",
                                "code": said("src/app/Coupon.java:1-2")})
        data["journey"].append({"gone": "Old check", "was": ORDER})
        self.assertBuilds(self.build(data))
        data = page_data(self.repo)

        self.assertEqual([lane["mark"] for lane in data["lanes"]], ["changed", "same", "changed", "added", "removed"])
        self.assertEqual(data["extra"]["coupon"]["mark"], "added")

    def test_scan_prints_each_stops_lane_and_whether_it_is_a_guess(self):
        self.repo.gather("--base", self.base)
        data = book()
        data["journey"][2]["layer"] = "Shop"
        self.repo.write_book(data)

        r = self.repo.scan()

        self.assertIn("layers: order [Other, guessed] → Checkout [Other, guessed] → discount [Shop]", r.stdout)

    # --- what the scripts find

    def test_tests_that_use_a_pages_symbols_are_found_new_first_then_changed_then_existing(self):
        self.assertBuilds(self.build(book()))

        tests = page_data(self.repo)["extra"]["discount"]["tests"]

        self.assertEqual([(t["name"], t["status"]) for t in tests],
                         [("A big order gets a discount", "new"), ("Zero is free", "changed")])

    def test_a_test_with_a_line_from_the_agent_keeps_that_line(self):
        data = book()
        data["journey"][2]["tests"] = [{"at": f"{ORDER_TEST}:16-20", "proves": "200 euro costs 190."}]
        self.assertBuilds(self.build(data))

        first = page_data(self.repo)["extra"]["discount"]["tests"][0]

        self.assertEqual((first["name"], first["proves"]), ("A big order gets a discount", "200 euro costs 190."))

    def test_a_setup_method_is_not_a_test(self):
        self.repo.write(ORDER_TEST, TEST_NOW.replace("class OrderTest {", "class OrderTest {\n    @BeforeEach\n    void setUp() {\n"
                                                                          "        new Order().discount(0);\n    }\n", 1))
        self.assertBuilds(self.build(book()))

        names = [t["name"] for t in page_data(self.repo)["extra"]["discount"]["tests"]]

        self.assertNotIn("Set up", names)
        self.assertIn("A big order gets a discount", names)

    def test_a_typescript_test_keeps_its_sentence_as_its_name(self):
        self.repo.write("src/app/order.spec.ts", "describe('order', () => {\n  it('gives a discount on a big order', () => {\n"
                                                 "    expect(discount(200)).toBe(10);\n  });\n});\n")
        self.assertBuilds(self.build(book(groups=[{"name": "Tests", "match": ["src/test/**", "**/*.spec.ts"], "text": "t"}, MAGIC])))

        names = [t["name"] for t in page_data(self.repo)["extra"]["discount"]["tests"]]

        self.assertIn("gives a discount on a big order", names)

    def test_other_code_that_uses_a_symbol_is_listed_and_code_on_the_journey_is_not(self):
        self.assertBuilds(self.build(book()))

        self.assertEqual(page_data(self.repo)["extra"]["discount"]["users"], {"src/app/Report.java": 1})

    def test_a_vendored_file_that_contains_a_symbol_is_not_a_user(self):
        self.repo.write("web/public/font/Glyphs.svg", '<glyph glyph-name="discount" d="M0 0"/>\n')

        self.assertBuilds(self.build(book(groups=[{"name": "Font", "match": ["src/test/**", "web/**"], "text": "t"}, MAGIC])))

        self.assertEqual(page_data(self.repo)["extra"]["discount"]["users"], {"src/app/Report.java": 1})

    def test_a_test_that_only_calls_a_symbol_on_another_object_is_not_a_test_of_the_page(self):
        self.repo.write("src/test/app/ReportTest.java",
                        "class ReportTest {\n    @Test\n    void capturesTheTotal() {\n"
                        "        verify(sender).send(captor.discount());\n    }\n}\n")

        self.assertBuilds(self.build(book()))

        names = [t["name"] for t in page_data(self.repo)["extra"]["discount"]["tests"]]
        self.assertNotIn("Captures the total", names)
        self.assertIn("A big order gets a discount", names)

    def test_a_test_that_names_the_pages_code_file_keeps_its_calls_on_other_objects(self):
        self.repo.write("src/test/app/OrderMockTest.java",
                        "class OrderMockTest {\n    @Test\n    void mocked() {\n"
                        "        Order order = mock(Order.class);\n        order.discount(1);\n    }\n}\n")

        self.assertBuilds(self.build(book()))

        self.assertIn("Mocked", [t["name"] for t in page_data(self.repo)["extra"]["discount"]["tests"]])

    def test_a_file_a_group_explains_is_not_reported_as_unshown(self):
        self.repo.write("src/app/Extra.java", "class Extra {\n    int x() {\n        return 1;\n    }\n}\n")
        self.repo.gather("--base", self.base)
        self.repo.write_book(book(groups=[{"name": "Extra", "match": ["src/test/**", "src/app/Extra.java"], "text": "t"}]))

        out = self.repo.scan().stdout

        self.assertNotIn("unshown src/app/Extra.java", out)
        self.assertIn(f"unshown {ORDER}", out)

    def test_a_group_can_explain_part_of_a_file(self):
        self.repo.gather("--base", self.base)
        self.repo.write_book(book(groups=[{"name": "Tests", "match": ["src/test/**"], "text": "t"},
                                          {"name": "Magic", "match": [f"{ORDER}:14-16"], "text": "A number for later."}]))

        self.assertNotIn(f"unshown {ORDER}", self.repo.scan().stdout)
        self.assertBuilds(self.repo.build())

    def test_a_group_range_past_the_end_of_its_file_stops_the_build(self):
        r = self.build(book(groups=[{"name": "Magic", "match": ["src/test/**", f"{ORDER}:14-99"], "text": "t"}]))

        self.assertProblem(r, f"group 'Magic': {ORDER} has 17 lines, not 99")

    def test_code_that_names_none_of_the_pages_symbols_is_a_note(self):
        data = book()
        data["journey"][0]["code"] = said(f"{ORDER}:14-16")
        data["groups"].append({"name": "Total", "match": [f"{ORDER}:6-8"], "text": "The total takes the discount off."})

        r = self.build(data)

        self.assertBuilds(r)
        self.assertIn(f"note: page order: none of its code holds the page's symbols (total)", r.stdout)

    def test_code_without_the_symbols_beside_code_that_holds_one_is_no_note(self):
        data = book()
        data["journey"][0]["code"] = said(f"{ORDER}:6-8", f"{ORDER}:14-16")  # a field or setter holds no method name

        r = self.build(data)

        self.assertBuilds(r)
        self.assertNotIn("holds the page's symbols", r.stdout)

    def test_sentence_length_notes_come_after_the_other_notes(self):
        data = book()
        data["journey"][0]["title"] = " ".join(["word"] * 25) + "."
        data["journey"][0]["code"] = said(f"{ORDER}:14-16")
        data["groups"].append({"name": "Total", "match": [f"{ORDER}:6-8"], "text": "The total takes the discount off."})

        r = self.build(data)

        notes = [line for line in r.stdout.splitlines() if line.startswith("note:")]
        self.assertIn("symbols", notes[0])
        self.assertIn("a sentence of 25 words", notes[-1])

    # --- the book and the repo

    def test_meta_names_the_commit_the_book_was_gathered_at(self):
        self.assertBuilds(self.build(book()))

        self.assertEqual(page_data(self.repo)["meta"], self.repo.git("rev-parse", "--short=7", "HEAD"))

    def test_meta_written_by_hand_stays(self):
        self.assertBuilds(self.build(book(meta="ADR-0022")))

        self.assertEqual(page_data(self.repo)["meta"], "ADR-0022")

    def test_a_new_head_after_gather_warns_that_refs_may_have_drifted(self):
        self.repo.gather("--base", self.base)
        was = self.repo.git("rev-parse", "HEAD")
        self.repo.write_book(book())
        now = self.repo.commit("moved on")

        r = self.repo.build()

        self.assertIn(f"book built against {was[:12]}, head is now {now[:12]}: refs may have drifted", r.stdout)

    def test_the_same_head_gives_no_drift_warning(self):
        r = self.build(book())

        self.assertNotIn("drifted", r.stdout)

    def test_a_book_outside_the_repo_builds_with_repo(self):
        with tempfile.TemporaryDirectory() as away:
            out = str(Path(away) / "b")
            g = self.repo.run("gather.py", out, "--base", self.base)
            self.assertEqual(g.returncode, 0, g.stderr)
            (Path(out) / "book.json").write_text(json.dumps(book()), encoding="utf-8")

            r = subprocess.run([sys.executable, str(SCRIPTS / "build.py"), out, "--repo", str(self.repo.root)],
                               cwd=away, capture_output=True, text=True, encoding="utf-8")
            s = subprocess.run([sys.executable, str(SCRIPTS / "scan.py"), out, "--repo", str(self.repo.root)],
                               cwd=away, capture_output=True, text=True, encoding="utf-8")

            self.assertBuilds(r)
            self.assertTrue(Path(out + ".html").is_file())
            self.assertEqual(s.returncode, 0, s.stderr)
            self.assertIn("== discount", s.stdout)

    def test_a_long_sentence_anywhere_in_the_book_is_a_note(self):
        data = book()
        data["journey"][2]["checks"][0]["ask"] = "Your decision: " + " ".join(["word"] * 25) + "?"
        data["groups"][0]["text"] = " ".join(["word"] * 21) + "."

        r = self.build(data)

        self.assertIn("note: page discount: a sentence of 27 words", r.stdout)
        self.assertIn("note: cover, news, groups, tryIt or retell: a sentence of 21 words", r.stdout)

    def test_a_long_sentence_in_a_behaviour_difference_is_a_note(self):
        r = self.build(book(differences=[{"moment": "Checkout", "before": "You pay 200 euro.", "after": "You pay 190 euro.",
                                          "differs": True, "why": " ".join(["word"] * 22) + ".", "page": "discount"}]))

        self.assertIn("note: differences: a sentence of 22 words", r.stdout)

    def test_a_book_without_notes_says_so(self):
        r = self.build(book())

        self.assertIn("no notes: every sentence has 20 words or fewer", r.stdout)

    def test_scan_groups_many_users_per_folder(self):
        for i in range(7):
            self.repo.write(f"src/templates/T{i}.java", f"class T{i} {{ int x = new Order().discount({i}); }}\n")

        self.repo.gather("--base", self.base)
        self.repo.write_book(book())
        out = self.repo.scan().stdout

        self.assertIn("used by 7 files in src/templates/ (src/templates/T0.java:1, ...)", out)
        self.assertIn("used by src/app/Report.java:1", out)

    def test_scan_warns_about_code_without_line_numbers(self):
        data = book()
        data["journey"][0]["code"] = said(ORDER)
        self.repo.gather("--base", self.base)
        self.repo.write_book(data)

        self.assertIn(f"code '{ORDER}' has no line numbers", self.repo.scan().stdout)

    def test_changed_code_that_no_page_shows_and_no_group_explains_stops_the_build_without_its_imports(self):
        r = self.build(book(groups=[TESTS]))

        self.assertProblem(r, f"{ORDER}:14-15: changed, but no page shows it and no group explains it")
        self.assertNotIn(f"{ORDER}:3", r.stdout)

    def test_the_cover_names_the_repos_written_rules_when_no_tool_checked_them(self):
        self.repo.write("AGENTS.md", "Read time from the clock.\n")
        self.repo.git("add", "AGENTS.md")

        self.assertBuilds(self.build(book(groups=[{"name": "Docs", "match": ["AGENTS.md", "src/test/**"], "text": "t"}, MAGIC])))

        self.assertEqual(page_data(self.repo)["rules"], ["AGENTS.md"])

    def test_a_finding_from_another_tool_lands_on_the_page_that_shows_its_code(self):
        self.repo.write("books/b/review.findings.json", json.dumps({
            "tool": "review", "checked": "the style guide", "findings": [
                {"id": "magic", "where": f"{ORDER}:11-11", "claim": "100 is a magic number.", "proof": "STYLE.md:3",
                 "sev": "low", "ask": "Your decision: name it, or keep it?"},
                {"id": "far", "where": "src/app/Report.java:1", "claim": "Report is far away.", "proof": "p",
                 "sev": "low", "ask": "a"}]}))

        self.assertBuilds(self.build(book()))
        data = page_data(self.repo)

        self.assertEqual([f["id"] for f in data["extra"]["discount"]["findings"]], ["review-magic"])
        self.assertEqual([f["id"] for f in data["extra"]["behind"]["findings"]], ["review-far"])
        self.assertEqual(data["tools"], [{"tool": "review", "checked": "the style guide", "count": 2}])
        self.assertEqual(data["rules"], [])

    def test_code_in_a_changed_file_shows_as_a_diff_and_other_code_as_lines(self):
        data = book()
        data["journey"][2]["why"][0]["proof"] = "src/app/Report.java:1"
        data["journey"][2]["checks"][0]["code"] = "src/app/Report.java:1"
        self.assertBuilds(self.build(data))
        extra = page_data(self.repo)["extra"]["discount"]

        self.assertIn("diff", extra["code"][0])
        self.assertEqual(extra["checkCode"]["edge"]["lines"], ["class Report { int x = new Order().discount(1); }"])

    def test_each_piece_of_code_says_what_it_does_and_changed_comments_come_last(self):
        self.repo.write(ORDER, ORDER_NOW.replace("        return 42;\n    }\n", "        return 42;\n    }\n    // 42 is the answer\n"))
        data = book()
        data["journey"][2]["code"] = [{"at": f"{ORDER}:17", "does": "Says why 42."},
                                      {"at": f"{ORDER}:10-12", "does": "Takes 10 euro off a big order."}]
        self.assertBuilds(self.build(data))
        code = page_data(self.repo)["extra"]["discount"]["code"]

        self.assertEqual([(v["ref"], v.get("does"), v.get("comments")) for v in code],
                         [(f"{ORDER}:10-12", "Takes 10 euro off a big order.", None), (f"{ORDER}:17-17", "Says why 42.", True)])

    def test_a_piece_of_code_carries_the_lines_around_it_from_the_diff(self):
        self.assertBuilds(self.build(book()))
        piece = page_data(self.repo)["extra"]["discount"]["code"][0]

        self.assertEqual([n for _, _, n in piece["above"]], [1, 2, 3, 4, 5, 6, "", 7, 8, 9])
        self.assertIn(["-", "        return price;", ""], piece["above"])
        self.assertEqual(piece["below"], [["+", "", 13], ["+", "    int unexplained() {", 14], ["+", "        return 42;", 15],
                                          [" ", "    }", 16], [" ", "}", 17]])

    def test_next_pieces_of_one_file_become_one_piece_with_the_lines_between_them(self):
        data = book()
        data["journey"][0]["code"] = said(f"{ORDER}:6-8", f"{ORDER}:14-16")
        self.assertBuilds(self.build(data))
        code = page_data(self.repo)["extra"]["order"]["code"]

        self.assertEqual(len(code), 1)
        self.assertEqual(code[0]["ref"], f"{ORDER}:6-16")
        first, second = code[0]["parts"]
        self.assertEqual([p["does"] for p in code[0]["parts"]], ["Shows Order.java:6-8.", "Shows Order.java:14-16."])
        self.assertEqual([n for _, _, n in first["below"]], [9, 10, 11, 12, 13])
        self.assertNotIn("above", second)
        self.assertEqual([n for _, _, n in second["below"]], [17])

    def test_pieces_far_apart_keep_20_lines_each_side_and_count_the_lines_between(self):
        self.repo.write("src/app/Long.java", "".join(f"int a{i};\n" for i in range(1, 101)))
        data = book(groups=[TESTS, MAGIC, {"name": "Long", "match": ["src/app/Long.java"], "text": "Numbers."}])
        data["journey"][0]["code"] = said(f"{ORDER}:6-8", "src/app/Long.java:5-5", "src/app/Long.java:90-90")
        self.assertBuilds(self.build(data))
        first, second = page_data(self.repo)["extra"]["order"]["code"][1]["parts"]

        self.assertEqual([n for _, _, n in first["above"]], [1, 2, 3, 4])
        self.assertEqual([n for _, _, n in first["below"]], list(range(6, 26)))
        self.assertEqual(first["skip"], 84 - 40)
        self.assertEqual([n for _, _, n in second["above"]], list(range(70, 90)))
        self.assertEqual([n for _, _, n in second["below"]], list(range(91, 101)))

    def test_changed_comments_stay_a_piece_of_their_own(self):
        self.repo.write(ORDER, ORDER_NOW.replace("        return 42;\n    }\n", "        return 42;\n    }\n    // 42 is the answer\n"))
        data = book()
        data["journey"][2]["code"] = said(f"{ORDER}:10-12", f"{ORDER}:17")
        self.assertBuilds(self.build(data))

        self.assertEqual(len(page_data(self.repo)["extra"]["discount"]["code"]), 2)

    def test_a_piece_of_code_that_does_not_say_what_it_does_stops_the_build(self):
        data = book()
        data["journey"][2]["code"] = [{"at": f"{ORDER}:10-12", "does": "Takes 10 euro off."}, f"{ORDER}:14-16"]

        r = self.build(data)

        self.assertNotEqual(r.returncode, 0)
        self.assertIn(f"page discount code {ORDER}:14-16: say what these lines do", r.stdout + r.stderr)
        self.assertNotIn(f"{ORDER}:10-12: say what", r.stdout + r.stderr)

    def test_a_changed_test_that_only_swaps_a_name_is_a_rename(self):
        sys.path.insert(0, str(SCRIPTS))
        from build import renames

        self.assertEqual(renames([["-", '  "lastClosure": null,', 5], ["+", '  "lastClosedOn": null,', 5], [" ", "}", 6]]),
                         [["lastClosure", "lastClosedOn"]])
        self.assertIsNone(renames([["-", '  "from": "2026-04-07",', 5], ["+", '  "from": "2026-04-10",', 5]]))
        self.assertIsNone(renames([["+", "    assertEquals(0, x);", 5]]))
        self.assertIsNone(renames([["-", "a(b);", 5], ["-", "c(d);", 5], ["+", "a(e);", 5]]))

    def test_scan_starts_with_the_count_of_changed_code_no_page_shows(self):
        self.repo.gather("--base", self.base)
        self.repo.write_book(book(groups=[TESTS]))

        out = self.repo.scan().stdout.splitlines()

        self.assertEqual(out[:2], ["1 changed range no page shows and no group explains: read each one",
                                   f"unshown {ORDER}: 14-15"])

    def test_a_symbol_that_much_unchanged_code_uses_is_too_generic_to_search_by(self):
        uses = [f"src/app/Use{i}.java" for i in range(11)]
        for i, path in enumerate(uses):
            self.repo.write(path, f"class Use{i} {{ int x = new Order().total(1); }}\n")
        self.repo.git("add", *uses)
        self.repo.git("commit", "-q", "-m", "uses")
        self.repo.gather("--base", self.repo.git("rev-parse", "HEAD"))
        self.repo.write_book(book())

        out = self.repo.scan().stdout

        self.assertIn("symbol 'total' is too generic: 11 lines outside the change use it", out)
        self.assertNotIn("used by src/app/Use", out)
        self.assertIn("used by src/app/Report.java:1", out)  # found by discount, which is narrow enough

    def test_scan_prints_the_tests_and_users_per_page(self):
        self.repo.gather("--base", self.base)
        self.repo.write_book(book(groups=[TESTS]))

        r = self.repo.scan()

        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"test new {ORDER_TEST}:16-19  A big order gets a discount", r.stdout)
        self.assertIn("used by src/app/Report.java:1", r.stdout)
        self.assertIn(f"unshown {ORDER}: 14-15", r.stdout)


class GatherTest(unittest.TestCase):
    def setUp(self):
        self.repo = GitSandbox()
        self.repo.write(ORDER, ORDER_BASE)
        self.repo.commit("base")

    def tearDown(self):
        self.repo.close()

    def test_a_ticket_base_is_unconfirmed_until_the_user_confirms_it(self):
        self.repo.git("checkout", "-q", "-b", "feature")
        self.repo.write(ORDER, ORDER_NOW)

        r = self.repo.run("gather.py", str(self.repo.root / "books/b"), "--ticket")

        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("UNCONFIRMED BASE", r.stdout)
        self.assertNotIn("read:", r.stdout)

    def test_a_new_book_keeps_its_name_when_no_session_holds_it(self):
        base = self.repo.git("rev-parse", "HEAD")
        self.repo.write(ORDER, ORDER_NOW)

        r = self.repo.run("gather.py", str(self.repo.root / "books/b"), "--base", base, "--new")

        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines()[0], f"book {self.repo.root.resolve() / 'books/b'}")
        self.assertTrue((self.repo.root / "books/b/facts.json").is_file())

    def test_a_new_book_takes_the_next_free_folder_when_another_session_holds_the_name(self):
        base = self.repo.git("rev-parse", "HEAD")
        self.repo.write(ORDER, ORDER_NOW)
        self.repo.write("books/b/book.json", '{"theirs": true}')

        r = self.repo.run("gather.py", str(self.repo.root / "books/b"), "--base", base, "--new")

        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines()[0], f"book {self.repo.root.resolve() / 'books/b-2'}")
        self.assertTrue((self.repo.root / "books/b-2/facts.json").is_file())
        self.assertEqual(sorted(p.name for p in (self.repo.root / "books/b").iterdir()), ["book.json"])

    def test_a_new_book_does_not_take_the_name_of_a_book_whose_page_is_left(self):
        base = self.repo.git("rev-parse", "HEAD")
        self.repo.write(ORDER, ORDER_NOW)
        self.repo.write("books/b.html", "theirs")

        r = self.repo.run("gather.py", str(self.repo.root / "books/b"), "--base", base, "--new")

        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines()[0], f"book {self.repo.root.resolve() / 'books/b-2'}")

    def test_a_session_lists_the_files_to_read(self):
        base = self.repo.git("rev-parse", "HEAD")
        self.repo.write(ORDER, ORDER_NOW)

        r = self.repo.run("gather.py", str(self.repo.root / "books/b"), "--base", base)

        self.assertIn(f"read: {ORDER} +", r.stdout)
        self.assertRegex(r.stdout, rf"read: {ORDER} \+\d+ -\d+ · changed 7-15\n")  # the added import is not a change to read


class MergedBranchTest(unittest.TestCase):
    """A ticket whose branch is already merged, and the default branch has moved on: no checkout needed."""

    def setUp(self):
        self.repo = GitSandbox()
        self.repo.write(ORDER, ORDER_BASE)
        self.repo.write(ORDER_TEST, TEST_BASE)
        self.repo.write("src/app/Report.java", "class Report { int x = new Order().discount(1); }\n")
        self.repo.commit("base")
        self.repo.git("checkout", "-q", "-b", "feature")
        self.repo.write(ORDER, ORDER_NOW)
        self.repo.write(ORDER_TEST, TEST_NOW)
        self.repo.commit("discount")
        self.repo.git("checkout", "-q", "main")
        self.repo.write("src/app/Later.java", "class Later {}\n")
        self.repo.commit("main moves on")
        self.repo.git("merge", "-q", "--no-ff", "-m", "merge feature", "feature")
        self.merge = self.repo.git("rev-parse", "HEAD")
        self.repo.write(ORDER, "class Order {}\n")  # later work on main, in the working tree
        self.repo.write("src/app/After.java", "class After {}\n")
        self.repo.git("branch", "-q", "-D", "feature")

    def tearDown(self):
        self.repo.close()

    def test_a_ticket_already_merged_names_the_merge_to_compare(self):
        r = self.repo.run("gather.py", str(self.repo.root / "books/b"), "--ticket", "--head", self.merge + "^2")

        self.assertNotEqual(r.returncode, 0)
        self.assertIn(f"--base {self.merge[:12]}^ --head {self.merge[:12]}", r.stderr)

    def test_the_merge_and_its_first_parent_hold_only_the_branchs_change(self):
        facts = self.repo.gather("--base", self.merge + "^", "--head", self.merge)

        self.assertEqual(sorted(f["path"] for f in facts["files"]), sorted([ORDER_TEST, ORDER]))
        self.assertEqual(facts["head"], self.merge)

    def test_gather_prints_the_diff_line_to_read_hunks_with(self):
        r = self.repo.run("gather.py", str(self.repo.root / "books/b"), "--base", self.merge + "^", "--head", self.merge)

        self.assertIn(f"git diff {self.repo.git('rev-parse', self.merge + '^')[:12]} {self.merge[:12]} -- <path>", r.stdout)

    def test_a_book_at_a_head_shows_the_code_of_that_commit_not_the_working_tree(self):
        self.repo.gather("--base", self.merge + "^", "--head", self.merge)
        self.repo.write_book(book())

        r = self.repo.build()

        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        data = page_data(self.repo)
        self.assertIn("discount", json.dumps(data["extra"]["discount"]["code"]))
        self.assertIn("Report.java", json.dumps(data["extra"]["discount"]["users"]))
        self.assertIn("A big order gets a discount", [t["name"] for t in data["extra"]["discount"]["tests"]])


if __name__ == "__main__":
    unittest.main()


FOLD_JAVA = "src/app/Fold.java"
FOLD_TS = "web/fold.ts"


def fold_book():
    return {
        "title": "T-2 · Folds", "why": "conversation",
        "cover": {"title": "Folds skip voids", "text": "A void slot broke the fold."},
        "heart": "java",
        "journey": [
            {"id": "ts", "g": "When", "label": "Web fold", "title": "The web folds the slots",
             "code": said(f"{FOLD_TS}:1-3"), "symbols": ["foldOf"]},
            {"id": "java", "g": "Then", "label": "Server fold", "title": "The server folds the slots",
             "code": said(f"{FOLD_JAVA}:1-5"), "symbols": ["foldOf"]},
        ],
        "groups": [{"name": "Tests", "match": ["src/test/**"], "text": "On the page they prove."}],
        "retell": "The web folds the slots. The server folds the slots.",
    }


class SharedSymbolTest(unittest.TestCase):
    """Two pages that share a symbol, a file that only names it in a comment or string, and a new fixture."""

    def setUp(self):
        self.repo = GitSandbox()
        self.repo.write(FOLD_JAVA, "class Fold {\n    static int foldOf(int[] xs) {\n        return 0;\n    }\n}\n")
        self.repo.write(FOLD_TS, "export function foldOf(xs) {\n  return 0;\n}\n")
        self.repo.write("src/test/app/FoldTest.java", "class FoldTest {\n    @Test\n    void foldsNothing() {\n"
                                                      "        assertEquals(0, Fold.foldOf(new int[0]));\n    }\n}\n")
        self.repo.write("web/fold.spec.ts", "it('folds nothing', () => {\n  expect(foldOf([])).toBe(0);\n});\n")
        self.repo.write("src/app/Portal.java", "class Portal { int x = Fold.foldOf(null); }\n")
        self.repo.write("web/portal.ts", "const x = foldOf([]);\n")
        self.repo.write("src/app/PortalIds.java", "class PortalIds {\n    // unlike foldOf, ids never fold\n"
                                                  "    /* foldOf */ String name = \"foldOf\";\n"
                                                  "    int foldOfCount;\n}\n")
        self.repo.write("src/test/app/FiringFixturesTest.java",
                        "class FiringFixturesTest {\n    @Test\n    void runsEveryFixture() {\n"
                        "        for (File f : dir(\"firing-fixtures\")) {\n            Fold.foldOf(read(f));\n"
                        "        }\n    }\n}\n")
        self.repo.write("src/test/resources/firing-fixtures/01-old.json", "{}\n")
        self.base = self.repo.commit("base")
        self.repo.write(FOLD_JAVA, "class Fold {\n    static int foldOf(int[] xs) {\n        return 1;\n    }\n}\n")
        self.repo.write(FOLD_TS, "export function foldOf(xs) {\n  return 1;\n}\n")
        self.repo.write("src/test/resources/firing-fixtures/16-void-slot.json", "{\"slots\": [null]}\n")

    def tearDown(self):
        self.repo.close()

    def extra(self):
        self.repo.gather("--base", self.base)
        self.repo.write_book(fold_book())
        r = self.repo.build()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return page_data(self.repo)["extra"]

    def test_a_test_shared_by_two_pages_is_on_the_page_of_its_own_language_only(self):
        extra = self.extra()

        self.assertEqual([t["file"] for t in extra["ts"]["tests"]], ["fold.spec.ts"])
        self.assertNotIn("fold.spec.ts", [t["file"] for t in extra["java"]["tests"]])
        self.assertEqual(extra["ts"]["elsewhere"]["src/test/app/FoldTest.java"], "java")

    def test_a_caller_shared_by_two_pages_is_on_the_page_of_its_own_language_only(self):
        extra = self.extra()

        self.assertEqual(extra["ts"]["users"], {"web/portal.ts": 1})
        self.assertEqual(extra["java"]["users"], {"src/app/Portal.java": 1})
        self.assertEqual(extra["java"]["elsewhere"]["web/portal.ts"], "ts")

    def test_a_file_that_names_a_symbol_only_in_comments_strings_or_longer_names_is_not_a_caller(self):
        extra = self.extra()

        self.assertNotIn("src/app/PortalIds.java", extra["java"]["users"])
        self.assertNotIn("src/app/PortalIds.java", extra["ts"]["users"])

    def test_a_new_fixture_in_a_folder_an_unchanged_test_names_is_a_new_entry(self):
        tests = self.extra()["java"]["tests"]

        self.assertIn(("Fixture 16-void-slot.json", "new"), [(t["name"], t["status"]) for t in tests])
        self.assertNotIn("Fixture 01-old.json", [t["name"] for t in tests])
        self.assertIn(("Runs every fixture", "existing"), [(t["name"], t["status"]) for t in tests])

    def test_a_fixture_that_two_test_files_read_is_listed_once(self):
        self.repo.write("src/test/app/FixtureOrderTest.java",
                        "class FixtureOrderTest {\n    @Test\n    void anyOrder() {\n"
                        "        Fold.foldOf(all(\"firing-fixtures\"));\n    }\n}\n")
        tests = self.extra()["java"]["tests"]

        self.assertEqual([t["name"] for t in tests].count("Fixture 16-void-slot.json"), 1)

    def test_a_data_file_whose_folder_is_only_a_word_in_a_package_name_is_no_fixture(self):
        self.repo.write("src/test/app/ai/FoldAiTest.java",
                        "package app.ai;\nclass FoldAiTest {\n    @Test\n    void folds() {\n"
                        "        Fold.foldOf(null);\n    }\n}\n")
        self.repo.write("src/main/resources/ai/tone.txt", "Be terse.\n")
        self.repo.gather("--base", self.base)
        data = fold_book()
        data["groups"][0]["match"].append("src/main/resources/**")
        self.repo.write_book(data)
        r = self.repo.build()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

        tests = page_data(self.repo)["extra"]["java"]["tests"]

        self.assertNotIn("Fixture tone.txt", [t["name"] for t in tests])
        self.assertIn("Folds", [t["name"] for t in tests])

    def test_a_test_named_after_a_pages_code_file_lands_on_that_page(self):
        self.repo.write("src/app/Other.java", "class Other {\n    static int foldOf(int x) {\n        return x;\n    }\n}\n")
        self.repo.gather("--base", self.base)
        data = fold_book()
        data["journey"].append({"id": "other", "g": "Then", "label": "Other", "title": "Other folds too",
                                "code": said("src/app/Other.java:1-5"), "symbols": ["foldOf"]})
        self.repo.write_book(data)
        r = self.repo.build()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

        extra = page_data(self.repo)["extra"]
        self.assertIn("FoldTest.java", [t["file"] for t in extra["java"]["tests"]])
        self.assertEqual(extra["other"]["elsewhere"].get("src/test/app/FoldTest.java"), "java")

    def test_scan_prints_a_shared_test_once_and_points_the_other_page_to_it(self):
        self.repo.gather("--base", self.base)
        self.repo.write_book(fold_book())

        out = self.repo.scan().stdout

        self.assertEqual(out.count("src/test/app/FoldTest.java:"), 1, out)
        self.assertIn("see page java: src/test/app/FoldTest.java", out)
