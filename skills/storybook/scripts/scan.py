#!/usr/bin/env python3
"""What a script can find for each page: the tests that mention its symbols, the other code that uses them, and
the changed code no page shows. build.py uses the same functions.

usage: scan.py <book-dir> [--repo <path>]
Prints first the changed code that no page shows yet, then, per page, the candidate tests (new ones first) and the
other users, so you can pick the tests worth a line in book.json.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gather  # noqa: E402
from book import code_refs, group_spans, layer, load, matches, pages  # noqa: E402
from source import Source, Span, ranges  # noqa: E402

PROSE = re.compile(r"\.(md|adoc|rst|txt)$")
# Files nobody on the team wrote: a symbol they happen to contain (a glyph name in a font) is no use of it.
VENDORED = re.compile(r"(^|/)(vendor|third_party|node_modules|public|static|assets|dist|build|target)/"
                      r"|\.(svg|min\.js|map|woff2?|ttf|eot)$")
MAX_TESTS = 8

# The start of one test: (pattern, the group holding its name, how its body ends, whether the name is a sentence)
TEST_START = [
    (re.compile(r"^\s*(?:@[\w.]+(?:\([^)]*\))?\s+)*(?:(?:public|protected|private|internal|static|suspend)\s+)*"
                r"(?:void|fun)\s+(\w+)\s*\("), 1, "braces", False),                          # Java, Kotlin
    (re.compile(r"^\s*(?:it|test)(?:\.\w+)?\s*\(\s*(['\"`])(.+?)\1"), 2, "braces", True),  # JS, TS
    (re.compile(r"^\s*(?:async\s+)?def\s+(test\w*)\s*\("), 1, "indent", False),             # Python
    (re.compile(r"^\s*func\s+(Test\w+)\s*\("), 1, "braces", False),                          # Go
]


def git_lines(root, *args, env=None):
    """git's output as lines. Pass the snapshot env, so files nobody committed yet count too."""
    r = subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return r.stdout.splitlines() if r.returncode in (0, 1) else []


def grep(root, symbols, env=None, head=None):
    """[(path, line number, text)] of every line in the tracked files, tests or not, that holds one of the symbols as
    a word: one search a page's tests, its users and the count of generic symbols all read. With a head, the files as
    they are in that commit."""
    if not symbols:
        return []
    args = ["grep", "-n", "-w", "-F", "-I"]
    for s in symbols:
        args += ["-e", s]
    args += [head] if head else []
    out = []
    for line in git_lines(root, *args, env=env):
        if head:
            line = line[len(head) + 1:]  # "<head>:path:line:text"
        path, num, text = line.split(":", 2)
        if not PROSE.search(path) and not VENDORED.search(path):
            out.append((path, int(num), text))
    return out


def _word(symbols):
    return re.compile(r"(?<![\w$])(?:" + "|".join(map(re.escape, symbols)) + r")(?![\w$])")


def uses(lines, symbols, tests):
    """{path: [line numbers]} of the lines (in tests, or the rest) that use one of the symbols as a word in code: not
    in a comment, nor (outside tests) in a string."""
    if not symbols:
        return {}
    word, hits = _word(symbols), {}
    for path, num, text in lines:
        if bool(gather.TEST.search(path)) == tests and word.search(code_only(path, text, strings=not tests)):
            hits.setdefault(path, []).append(num)
    return hits


# A symbol that more lines outside the change use than this is too generic to find a page's tests and users by
# ("submit"): its hits would bury the rest of the scan.
MAX_HITS = 10


def generic(symbols, lines, source):
    """{symbol: lines of unchanged code that use it} for each of the symbols that is too generic to search by."""
    if not symbols:
        return {}
    word, counts = _word(symbols), {}
    for path, _, text in lines:
        if path not in source.changed and not gather.TEST.search(path):
            for sym in set(word.findall(code_only(path, text))):
                counts[sym] = counts.get(sym, 0) + 1
    return {sym: n for sym, n in counts.items() if n > MAX_HITS}


# Comments per language family, by file extension. Files of other kinds are searched as they are.
SLASH_COMMENTS = re.compile(r"\.(java|kt|kts|scala|groovy|[cm]?[jt]sx?|go|cs|swift|c|h|cc|cpp|hpp|rs|dart|php)$")
HASH_COMMENTS = re.compile(r"\.(py|rb|sh|bash|pl|r|R)$")
STRING = r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`[^`]*`'


def code_only(path, text, strings=True):
    """One line with its comments (and strings) blanked, as far as a regex per language family can tell."""
    if SLASH_COMMENTS.search(path):
        if re.match(r"\s*\*", text):
            return ""
        comment = r"//.*|/\*.*?(?:\*/|$)"
    elif HASH_COMMENTS.search(path):
        comment = r"#.*"
    else:
        return text

    def blank(m):
        return m.group() if m.group()[0] in "\"'`" and not strings else " "
    return re.sub(STRING + "|" + comment, blank, text)


def humanize(name):
    """aMinMaxChoreDoneLate → "A min max chore done late"; test_a_thing → "A thing"."""
    name = re.sub(r"^test_?", "", name)
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", name.replace("_", " ")).split()
    text = " ".join(w if w.isupper() and len(w) > 1 else w.lower() for w in words)
    return text[:1].upper() + text[1:]


# Methods that prepare or clean up around tests, which a "void name(" pattern also finds.
SETUP = re.compile(r"setUp|tearDown|setup|teardown|init|before|after|(before|after)(Each|All|Class|Method)?|setUpClass|tearDownClass")


def test_blocks(lines):
    """(start, end, name) of each test in a file's lines, numbered from 1."""
    blocks = []
    for i, line in enumerate(lines):
        for rx, group, ending, sentence in TEST_START:
            m = rx.match(line)
            if not m:
                continue
            if not sentence and SETUP.fullmatch(m.group(group)):
                break
            end = _brace_end(lines, i) if ending == "braces" else _indent_end(lines, i)
            if end is not None:
                name = m.group(group)
                blocks.append((i + 1, end + 1, name if sentence else humanize(name)))
            break
    return blocks


def _brace_end(lines, i):
    depth, opened = 0, False
    for j in range(i, min(len(lines), i + 400)):
        depth += lines[j].count("{") - lines[j].count("}")
        opened = opened or "{" in lines[j]
        if opened and depth <= 0:
            return j
    return None


def _indent_end(lines, i):
    indent = len(lines[i]) - len(lines[i].lstrip())
    end = i
    for j in range(i + 1, len(lines)):
        if lines[j].strip() and len(lines[j]) - len(lines[j].lstrip()) <= indent:
            break
        if lines[j].strip():
            end = j
    return end


def added_lines(source, path):
    if path not in source.changed:
        return set()
    return {pos for mark, _, pos in source.diff(path) if mark == "+"}


def tests_for(page, lines, source, symbols):
    """The tests whose lines (from grep) use one of the symbols, and the fixtures they read that the change adds or
    changes: new ones first, then changed, then existing."""
    found = []
    for path, nums in uses(lines, symbols, tests=True).items():
        text = source.text(path)
        if text is None or only_foreign_calls(text, nums, symbols, anchors(page)):
            continue
        added = added_lines(source, path)
        for start, end, name in test_blocks(text):
            if any(start <= n <= end for n in nums):
                status = "new" if start in added else "changed" if any(start <= n <= end for n in added) else "existing"
                found.append({"at": f"{path}:{start}-{end}", "name": name, "status": status})
        listed = {t["at"] for t in found}
        found += [f for f in fixtures_of(path, text, source) if f["at"] not in listed]  # one entry, however many tests read it
    found.sort(key=lambda t: (["new", "changed", "existing"].index(t["status"]), t["at"]))
    return found


def stem(path):
    """The name of a file without its folder, its extensions, and a test suffix: FeedbackServiceTest.java and
    feedbackService.test.ts are both about FeedbackService."""
    name = path.rsplit("/", 1)[-1].split(".", 1)[0]
    return re.sub(r"(?<=[a-z0-9])(Tests?|IT|Spec)$|^test_|_test$", "", name)


def anchors(page):
    """Words that tie a file to a page: its type names and the names of its code files."""
    out = {s for s in page.get("symbols", []) if s[:1].isupper()}
    out |= {stem(Span.parse(r).path) for r in page.get("code", []) if Span.parse(r)}
    return {a for a in out if len(a) > 2 and a.lower() not in GENERIC_STEMS}


GENERIC_STEMS = {"index", "main", "app", "api", "types", "utils", "util", "helpers", "common", "init", "mod", "lib"}


def only_foreign_calls(text, nums, symbols, anchor_words):
    """Whether every hit is a call of a lowercase symbol on some other object, as captor.capture() for a page whose
    symbol is capture, in a file that names nothing else of the page. Such a file uses another thing that has the
    same name."""
    lower = [s for s in symbols if s[:1].islower()]
    body = "\n".join(text)
    if not lower or any(re.search(rf"(?<![\w$]){re.escape(a)}(?![\w$])", body) for a in anchor_words):
        return False
    foreign = re.compile(r"(?<![\w$])[a-z_$][\w$]*\s*\.\s*(?:" + "|".join(map(re.escape, lower)) + r")(?![\w$])")
    bare = re.compile(r"(?<![\w$.])(?:" + "|".join(map(re.escape, symbols)) + r")(?![\w$])")
    return all(foreign.search(text[n - 1]) and not bare.search(text[n - 1]) for n in nums if n <= len(text))


DATA = re.compile(r"\.(json|ya?ml|csv|tsv|xml|txt|toml|sql|ndjson|jsonl|html|feature)$")


def fixtures_of(test_path, text, source):
    """Data files the change adds or changes in a folder the test file names, like "firing-fixtures": a test that
    runs every file in a folder is new work when one of its files is new, though the test itself is not."""
    body = "\n".join(text)
    out = []
    for path, f in sorted(source.changed.items()):
        folder = path.rsplit("/", 2)[-2] if path.count("/") else ""
        # The folder as a path in a string ("firing-fixtures", "/firing-fixtures/"), not a word in a package name
        if f["status"] in "AMRC" and DATA.search(path) and folder \
                and re.search(rf"[\"'`/\\]{re.escape(folder)}[\"'`/\\]", body):
            lines = source.text(path) or [""]
            out.append({"at": f"{path}:1-{len(lines)}", "name": f"Fixture {path.rsplit('/', 1)[-1]}",
                        "status": "new" if f["status"] == "A" else "changed", "via": test_path})
    return out


def users_of(symbols, lines, on_journey):
    """Code outside the journey whose lines (from grep) use one of the symbols: path → first line."""
    return {path: nums[0] for path, nums in sorted(uses(lines, symbols, tests=False).items()) if path not in on_journey}


FAMILY = {"java": "jvm", "kt": "jvm", "kts": "jvm", "scala": "jvm", "groovy": "jvm", "ts": "js", "tsx": "js",
          "js": "js", "jsx": "js", "mjs": "js", "cjs": "js", "py": "py", "go": "go", "cs": "cs", "rb": "rb", "rs": "rs"}


def family(path):
    ext = path.rsplit(".", 1)[-1] if "." in path.rsplit("/", 1)[-1] else ""
    return FAMILY.get(ext, ext)


def closeness(path, page):
    """How close a file is to a page's code: the same file, then a test named after it (FooTest for Foo), then the
    same language, then the most folders shared. A test folder counts as the main folder beside it."""
    best = (False, False, False, 0)
    folders = lambda p: re.sub(r"(^|/)(test|tests|__tests__|spec)/", r"\1main/", p).split("/")[:-1]
    for ref in page.get("code", []):
        span = Span.parse(ref)
        if span:
            shared = 0
            for a, b in zip(folders(path), folders(span.path)):
                if a != b:
                    break
                shared += 1
            best = max(best, (path == span.path, stem(path) == stem(span.path), family(path) == family(span.path), shared))
    return best


def owner(path, candidates):
    """The one page, of those that found the file, it belongs on: the closest. When two are as close, the one further
    down the journey: its code is the more specific, and a test that reaches it through the pages above is about it."""
    return max(reversed(candidates), key=lambda p: closeness(path, p))["id"]


def per_page(all_pages, root, source, on_journey):
    """Each page's tests and users, each on one page only, so two pages that share a symbol do not repeat each
    other: {page id: {"tests", "users", "elsewhere": {path: the page it is on}, "generic": {symbol: lines}}}. A
    symbol too generic to search by is left out (see MAX_HITS). A test the book names on a page stays on that page;
    the rest go to the closest page that found them (see owner)."""
    found = {}
    for p in all_pages:
        symbols = p.get("symbols", [])
        lines = grep(root, symbols, env=source.env, head=source.head)
        wide = generic(symbols, lines, source)
        narrow = [s for s in symbols if s not in wide]
        found[p["id"]] = {"tests": tests_for(p, lines, source, narrow),
                          "users": users_of(narrow, lines, on_journey) if symbols else None,
                          "elsewhere": {}, "generic": wide}
    named = [(Span.parse(t["at"]), p["id"]) for p in all_pages for t in p.get("tests", []) if Span.parse(t["at"])]
    homes = {}
    for kind, files in (("tests", _test_files), ("users", lambda users: list(users or {}))):
        finders = {}
        for p in all_pages:
            for path in files(found[p["id"]][kind]):
                finders.setdefault((kind, path), []).append(p)
        homes.update({key: owner(key[1], ps) for key, ps in finders.items()})
    for p in all_pages:
        mine = found[p["id"]]
        kept = []
        for t in mine["tests"]:
            span = Span.parse(t["at"])
            home = next((pid for s, pid in named if s.path == t.get("via") or
                         s.path == span.path and s.start <= span.end and span.start <= s.end), None) \
                or homes["tests", _test_file(t)]
            if home == p["id"]:
                kept.append(t)
            else:
                mine["elsewhere"].setdefault(span.path, home)
        mine["tests"] = kept
        for path in list(mine["users"] or {}):
            if homes["users", path] != p["id"]:
                mine["elsewhere"][path] = homes["users", path]
                del mine["users"][path]
    return found


def _test_file(test):
    """The file a found test is judged by: its own, or for a fixture the test file that reads it."""
    return test.get("via") or Span.parse(test["at"]).path


def _test_files(tests):
    return [_test_file(t) for t in tests]


def shown_spans(book):
    """Every span of code some page shows."""
    spans = []
    for page in pages(book):
        for ref in code_refs(page):
            span = Span.parse(ref)
            if span:
                spans.append(span)
    for stop in book.get("journey", []):
        if "grey" in stop and Span.parse(stop.get("at")):
            spans.append(Span.parse(stop["at"]))
    return spans


def _hidden(book, facts, source):
    """Per read-tier file that no group explains: (its changed lines that no page shows and no group explains, the
    number of its changed lines). Imports, blank lines and lone brackets do not count."""
    spans = shown_spans(book) + group_spans(book)
    grouped = [g.get("match", []) for g in book.get("groups", [])]
    out = {}
    for f in facts["files"]:
        if f["tier"] != "read" or f["status"] == "D" or any(matches(m, f["path"]) for m in grouped):
            continue
        path = f["path"]
        covered = [s for s in spans if s.path == path]
        changed = source.changed_lines(path)
        out[path] = (sorted(n for n in changed if not any(s.start <= n <= s.end for s in covered)), len(changed))
    return out


def unshown(book, facts, source):
    """Changed lines in read-tier files that no page shows and no group explains: {path: [[from, to], ...]}."""
    out = {}
    for path, (lines, _) in _hidden(book, facts, source).items():
        if lines:
            out[path] = ranges(lines)
    return out


# A file a page shows, but whose changed lines are mostly on no page and in no group: probably one example of a
# pattern, with the rest hidden. Small files are left alone: a few lines in the "not shown" list read fine.
MOSTLY_HIDDEN = 0.5
HIDDEN_LINES = 20


def mostly_hidden(book, facts, source):
    """[(path, hidden lines, changed lines)] for each file a page shows that hides most of its change."""
    on_page = {s.path for s in shown_spans(book)}
    return [(path, len(lines), total) for path, (lines, total) in _hidden(book, facts, source).items()
            if path in on_page and len(lines) >= HIDDEN_LINES and len(lines) > MOSTLY_HIDDEN * total]


def findings(book_dir):
    """Every *.findings.json next to the book: [(file name, data)]."""
    out = []
    for p in sorted(Path(book_dir).glob("*.findings.json")):
        out.append((p.name, json.loads(p.read_text(encoding="utf-8"))))
    return out


RULE_FILES = ["AGENTS.md", "CLAUDE.md", "CONTRIBUTING.md", "CODING_STANDARDS.md", "STYLEGUIDE.md", "STYLE.md"]
ADR_DIRS = ["docs/adr", "doc/adr", "adr", "docs/decisions", "docs/architecture/decisions"]


def written_rules(root, source):
    """The repo's written rules for code, as paths: for the cover, when no tool checked them."""
    listing = ("ls-tree", "-r", "--name-only", source.head) if source.head else ("ls-files",)
    tracked = set(git_lines(root, *listing, env=source.env))
    found = sorted(p for p in tracked if p.rsplit("/", 1)[-1] in RULE_FILES and p.count("/") <= 2)
    found += [d + "/" for d in ADR_DIRS if any(p.startswith(d + "/") for p in tracked)]
    return found


MAX_USERS = 5


def used_by(users):
    """The users to print: each one while there are few, else one line per folder that holds more than one."""
    if len(users) <= MAX_USERS:
        return [f"{path}:{line}" for path, line in users.items()]
    folders = {}
    for path, line in users.items():
        folders.setdefault(path.rsplit("/", 1)[0] + "/" if "/" in path else "", []).append(f"{path}:{line}")
    return [found[0] if len(found) == 1 else f"{len(found)} files in {folder} ({found[0]}, ...)"
            for folder, found in sorted(folders.items(), key=lambda kv: -len(kv[1]))]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("book_dir")
    ap.add_argument("--repo", help="the repo the book is about, when the book's folder is not inside it")
    args = ap.parse_args(argv)
    book_dir = Path(args.book_dir).resolve()
    root = gather.repo_root(args.repo, book_dir)
    saved = json.loads((book_dir / "facts.json").read_text(encoding="utf-8"))
    book = load(book_dir)
    sys.stdout.reconfigure(encoding="utf-8")
    moved = gather.drift(saved, root)
    if moved:
        print(f"warning: {moved}")
    with gather.snapshot(root, gather.books_folder(book_dir, root)) as env:
        facts = gather.collect(saved["base"], root, env, saved.get("head"))
        source = Source(root, saved["base"], facts, env)
        on_journey = {Span.parse(r).path for p in pages(book) for r in code_refs(p) if Span.parse(r)}
        hidden = unshown(book, facts, source)
        count = sum(len(r) for r in hidden.values())
        print(f"{count} changed range{'' if count == 1 else 's'} no page shows and no group explains"
              + (": read each one" if count else ""))
        for path, found_ranges in hidden.items():
            print(f"unshown {path}: " + ", ".join(f"{a}-{b}" for a, b in found_ranges))
        print("layers: " + " → ".join(f"{s.get('id') or s.get('grey') or s.get('gone')} [{layer(s)}"
                                       f"{'' if s.get('layer') else ', guessed'}]" for s in book.get("journey", [])))
        found = per_page(pages(book), root, source, on_journey)
        for page in pages(book):
            print(f"== {page['id']}: {page.get('title', '')}")
            for ref in page.get("code", []):
                if not Span.parse(ref):
                    print(f"  code {ref!r} has no line numbers: it shows nothing. Write path:from-to")
            if not page.get("symbols"):
                print("  (no symbols: add the names in this page's code to find its tests and other users)")
                continue
            mine = found[page["id"]]
            for sym, n in mine["generic"].items():
                print(f"  symbol {sym!r} is too generic: {n} lines outside the change use it. Narrow it, as a "
                      "longer or qualified name, to find its tests and users")
            for t in mine["tests"][:MAX_TESTS * 2]:
                print(f"  test {t['status']} {t['at']}  {t['name']}")
            for line in used_by(mine["users"]):
                print(f"  used by {line}")
            for path, pid in mine["elsewhere"].items():
                print(f"  see page {pid}: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
