"""check.py, run as the agent runs it: on a description file, before it is published."""
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECK = ROOT / "skills" / "review-brief" / "scripts" / "check.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures"

GOOD = textwrap.dedent("""\
    ## 🎯 Goal

    An order above 100 euro gets 10 euro off.

    ## 🔀 Before vs after

    ```mermaid
    flowchart LR
        order["You order: 200 euro"] --> discount{"Above 100?"}
        discount -- yes --> off["190 euro"]
    ```

    | Moment | Before | After | Differs? |
    |---|---|---|---|
    | Order of 200 euro | 200 euro | 190 euro | yes: the discount is new |
    | Order of 50 euro | 50 euro | 50 euro | no |

    ## 🧪 How to test

    - Order for 200 euro. You pay 190 euro.

    🤖 Generated with an agent
    """)


def run(text):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "description.md"
        path.write_text(text, encoding="utf-8")
        r = subprocess.run([sys.executable, "-X", "warn_default_encoding", "-W", "error::EncodingWarning",
                            str(CHECK), str(path)], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout.strip()


class Passes(unittest.TestCase):
    def test_a_small_brief(self):
        self.assertEqual(run(GOOD), (0, "ok"))

    def test_a_real_brief_with_every_section(self):
        code, out = run((FIXTURES / "pr-93.md").read_text(encoding="utf-8"))
        self.assertEqual((code, out), (0, "ok"))

    def test_a_dutch_brief(self):
        dutch = (GOOD.replace("## 🎯 Goal", "## 🎯 Doel").replace("## 🧪 How to test", "## 🧪 Testen")
                 .replace("Before vs after", "Voor vs na").replace("yes: the discount", "ja: de korting")
                 .replace("| no |", "| nee |"))
        self.assertEqual(run(dutch), (0, "ok"))

    def test_a_heading_inside_a_code_block_is_not_a_section(self):
        text = GOOD.replace("## 🧪 How to test", "```markdown\n## Not a section\n```\n\n## 🧪 How to test")
        self.assertEqual(run(text), (0, "ok"))


class Fails(unittest.TestCase):
    def assertProblem(self, text, *parts):
        code, out = run(text)
        self.assertEqual(code, 1, out)
        for part in parts:
            self.assertIn(part, out)

    def test_a_yes_without_why(self):
        self.assertProblem(GOOD.replace("yes: the discount is new", "yes"), "'yes' says the behaviour differs")

    def test_a_differs_cell_that_is_neither_yes_nor_no(self):
        self.assertProblem(GOOD.replace("| no |", "| maybe |"), "start it with yes or no")

    def test_a_caveat_section(self):
        self.assertProblem(GOOD + "\n## ⚠️ Caveats\n\n- Not tested in a browser.\n",
                           "unknown section '## ⚠️ Caveats'", "your reply to the user")

    def test_a_missing_goal(self):
        self.assertProblem(GOOD.split("## 🔀")[0].replace("## 🎯 Goal", "") + "## 🔀" + GOOD.split("## 🔀")[1],
                           "🎯 Goal section is missing")

    def test_a_missing_test_section(self):
        self.assertProblem(GOOD.split("## 🧪")[0], "🧪 How to test section is missing")

    def test_sections_out_of_order(self):
        goal, rest = GOOD.split("## 🔀")
        before, tests = rest.split("## 🧪")
        self.assertProblem(goal + "## 🧪" + tests + "\n## 🔀" + before, "out of order")

    def test_a_section_twice(self):
        self.assertProblem(GOOD + "\n## 🧪 How to test\n\n- Again.\n", "🧪 appears twice")

    def test_a_long_goal(self):
        self.assertProblem(GOOD.replace("gets 10 euro off.", "gets 10 euro off.\nA.\nB.\nC."),
                           "Goal has 4 lines")

    def test_too_many_why_bullets(self):
        why = "## 🤔 Why like this\n\n" + "".join(f"- Reason {i}.\n" for i in range(4)) + "\n"
        self.assertProblem(GOOD.replace("## 🧪", why + "## 🧪"), "🤔 has 4 bullets")

    def test_a_plan_section_without_a_diagram(self):
        plan = "## 📍 Where in the plan\n\nStep 2 of 3.\n\n"
        self.assertProblem(GOOD.replace("## 🔀", plan + "## 🔀"), "📍 section has no mermaid diagram")

    def test_a_diagram_without_a_type(self):
        self.assertProblem(GOOD.replace("flowchart LR\n", ""), "names no diagram type")

    def test_a_diagram_with_an_open_bracket(self):
        self.assertProblem(GOOD.replace('off["190 euro"]', 'off["190 euro"'), "brackets do not close")

    def test_a_diagram_with_an_open_quote(self):
        self.assertProblem(GOOD.replace('off["190 euro"]', 'off["190 euro]'), "quote does not close")

    def test_a_table_row_with_a_missing_cell(self):
        self.assertProblem(GOOD.replace("| Order of 50 euro | 50 euro | 50 euro | no |", "| Order of 50 euro | 50 euro | no |"),
                           "table row has 3 cells")


if __name__ == "__main__":
    unittest.main()
