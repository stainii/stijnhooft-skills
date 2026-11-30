"""The repo itself: each skill installs, and every link and picture in the docs points at a file."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILLS = sorted(p for p in (ROOT / "skills").iterdir() if p.is_dir())
MAX_DESCRIPTION = 1024  # the longest description an agent loads
SKIP = {".git", ".claude", "node_modules"}


def docs():
    for p in sorted(ROOT.rglob("*.md")):
        if not SKIP & set(p.relative_to(ROOT).parts) and "fixtures" not in p.parts:
            yield p


def without_code(text):
    """The text with fenced and inline code blanked out: a path in an example is not a link."""
    text = re.sub(r"^```.*?^```", "", text, flags=re.S | re.M)
    return re.sub(r"`[^`\n]*`", "", text)


def frontmatter(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return None
    fields = {}
    for line in m.group(1).splitlines():
        key, _, value = line.partition(":")
        if value:
            fields[key.strip()] = value.strip().strip('"')
    return fields


def targets(path):
    """Each local file a doc points at: markdown links and images, and HTML src and srcset."""
    text = without_code(path.read_text(encoding="utf-8"))
    found = re.findall(r"\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)", text)
    found += re.findall(r'(?:src|srcset|href)="([^"]+)"', text)
    for t in found:
        if re.match(r"[a-z]+:", t) or t.startswith("#"):
            continue
        t = t.split("#")[0]
        t = re.sub(r":\d+(-\d+)?$", "", t)  # file.py:12 points at a line
        if t:
            yield t


class Skills(unittest.TestCase):
    def test_there_are_skills(self):
        self.assertTrue(SKILLS)

    def test_each_skill_has_its_two_files(self):
        for skill in SKILLS:
            for name in ("SKILL.md", "README.md"):
                with self.subTest(skill=skill.name, file=name):
                    self.assertTrue((skill / name).is_file())

    def test_the_name_is_the_folder(self):
        for skill in SKILLS:
            with self.subTest(skill=skill.name):
                fields = frontmatter(skill / "SKILL.md")
                self.assertIsNotNone(fields, "SKILL.md starts without a --- frontmatter block")
                self.assertEqual(fields.get("name"), skill.name)

    def test_the_description_fits(self):
        for skill in SKILLS:
            with self.subTest(skill=skill.name):
                description = frontmatter(skill / "SKILL.md").get("description", "")
                self.assertTrue(description, "no description: an agent cannot pick the skill")
                self.assertLessEqual(len(description), MAX_DESCRIPTION)

    def test_the_readme_lists_each_skill(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for skill in SKILLS:
            with self.subTest(skill=skill.name):
                self.assertIn(f"](skills/{skill.name}/README.md)", readme)


class Links(unittest.TestCase):
    def test_every_local_link_and_picture_exists(self):
        for doc in docs():
            for target in targets(doc):
                with self.subTest(doc=str(doc.relative_to(ROOT)), target=target):
                    self.assertTrue((doc.parent / target).exists(), f"{target} does not exist")

    def test_every_dark_picture_has_a_light_one(self):
        for doc in docs():
            text = doc.read_text(encoding="utf-8")
            for dark in re.findall(r'srcset="([^"]*-dark\.[a-z]+)"', text):
                light = dark.replace("-dark.", "-light.")
                with self.subTest(doc=str(doc.relative_to(ROOT)), picture=dark):
                    self.assertIn(f'src="{light}"', text, "the <img> fallback is not the light copy")


if __name__ == "__main__":
    unittest.main()
