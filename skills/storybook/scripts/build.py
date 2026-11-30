#!/usr/bin/env python3
"""Check a book against the code and render <book-dir>.html.

usage: build.py <book-dir> [--repo <path>]
--repo names the repo when the book's folder is not inside it.
Prints "ok <path>" and the WRITING.md guidelines the book breaks (or "no notes"), or one problem per line and exits 1.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gather  # noqa: E402
import scan  # noqa: E402
from book import by_weight, code_refs, layer, load, mark, pages, problems  # noqa: E402
from source import Source, Span  # noqa: E402

TEMPLATE = Path(__file__).resolve().parent.parent / "template.html"
DATA_SLOT = "/*BOOK_DATA*/"


def view(source, span, context=0):
    """The code behind a span: its diff when it holds changed lines, else its lines as they are now."""
    a, b = span.start - context, span.end + context
    if span.path in source.changed:
        picked = [[m, t, "" if m == "-" else pos] for m, t, pos in source.diff(span.path) if a <= pos <= b]
        if any(m != " " for m, _, _ in picked):
            return {"ref": f"{span.path}:{span.start}-{span.end}", "diff": picked}
    text = source.text(span.path) or []
    a, b = max(a, 1), min(b, len(text))
    return {"ref": f"{span.path}:{span.start}-{span.end}", "start": a, "lines": text[a - 1:b]}


def comments_only(v):
    """Whether every changed line in a view is a comment (or blank): such code says what the code does, it does not
    do it."""
    if "diff" not in v:
        return False
    path = v["ref"].rsplit(":", 1)[0]
    changed = [t for m, t, _ in v["diff"] if m != " "]
    return any(t.strip() for t in changed) and all(not scan.code_only(path, t).strip() for t in changed)


def page_code(page, source):
    """The views of a page's code, each with what it does. The code that does the work comes first, and changed
    comments come last: the reviewer meets the behaviour before its description."""
    notes = page.get("does") or []
    views = []
    for i, ref in enumerate(page.get("code", [])):
        v = view(source, Span.parse(ref))
        if i < len(notes) and notes[i]:
            v["does"] = notes[i]
        if comments_only(v):
            v["comments"] = True
        views.append(v)
    return [v for v in views if not v.get("comments")] + [v for v in views if v.get("comments")]


TOKEN = re.compile(r"\w+|[^\w\s]")
NAME = re.compile(r"[A-Za-z_$][\w$]*")


def renames(diff):
    """[[old, new], ...] when every changed line only swaps one name for another, as a test that follows a rename;
    None when a line changes anything else."""
    pairs, removed = [], []
    for m, t, _ in diff + [[" ", "", 0]]:
        if m == "-":
            removed.append(t)
            continue
        if m == "+":
            if not removed:
                return None
            old, new = TOKEN.findall(removed.pop(0)), TOKEN.findall(t)
            if len(old) != len(new):
                return None
            for a, b in zip(old, new):
                if a != b:
                    if not (NAME.fullmatch(a) and NAME.fullmatch(b)):
                        return None
                    if [a, b] not in pairs:
                        pairs.append([a, b])
            continue
        if removed:
            return None
    return pairs or None


def overlaps(span, other):
    return span.path == other.path and span.start <= other.end and other.start <= span.end


def home(span, all_pages):
    """The page that shows this code: one whose code overlaps it, else one with code in the same file."""
    for exact in (True, False):
        for p in all_pages:
            for ref in p.get("code", []):
                s = Span.parse(ref)
                if s and (overlaps(s, span) if exact else s.path == span.path):
                    return p["id"]
    return "behind"


def tests(page, found, source):
    """The page's tests: the ones the book names, with what each proves, then the ones the scan found for it."""
    found = list(found)
    out = []
    for t in page.get("tests", []):
        span = Span.parse(t["at"])
        match = next((f for f in found if overlaps(Span.parse(f["at"]), span)), None)
        if match:
            found.remove(match)
        if match:
            status = match["status"]
        else:
            added = scan.added_lines(source, span.path)
            status = "new" if span.start in added else "changed" if added & set(range(span.start, span.end + 1)) else "existing"
        out.append({"name": match["name"] if match else f"{span.path.rsplit('/', 1)[-1]}:{span.start}",
                    "file": span.path.rsplit("/", 1)[-1], "status": status, "proves": t["proves"],
                    "code": view(source, span)})
    for f in found[:max(0, scan.MAX_TESTS - len(out))]:
        span = Span.parse(f["at"])
        entry = {"name": f["name"], "file": span.path.rsplit("/", 1)[-1], "status": f["status"],
                 "code": view(source, span)}
        swapped = renames(entry["code"]["diff"]) if f["status"] == "changed" and "diff" in entry["code"] else None
        if swapped:
            entry["renames"] = swapped
        out.append(entry)
    return out


def finding_cards(book_dir, all_pages, source):
    """Findings from other tools, as review points per page: ({page id: [card]}, [tool])."""
    cards, tools = {}, []
    for name, data in scan.findings(book_dir):
        tool = data.get("tool") or name.removesuffix(".findings.json")
        tools.append({"tool": tool, "checked": data.get("checked", ""), "count": len(data.get("findings", []))})
        for f in data.get("findings", []):
            span = Span.parse(f.get("where"))
            page = home(span, all_pages) if span else "behind"
            card = {"id": f"{tool}-{f.get('id', len(cards))}", "sev": f.get("sev", "med"), "kind": f"{tool} finding",
                    "title": f.get("claim", ""), "text": f.get("proof", ""), "ask": f.get("ask", "")}
            if span and not source.place_problem(span):
                card["view"] = view(source, span)
            cards.setdefault(page, []).append(card)
    return cards, tools


def render_data(book, book_dir, facts, root, source):
    all_pages = pages(book)
    on_journey = {Span.parse(r).path for p in all_pages for r in code_refs(p) if Span.parse(r)}
    found, tools = finding_cards(book_dir, all_pages, source)
    scanned = scan.per_page(all_pages, root, source, on_journey)
    extra = {"behind": {"unshown": [], "findings": found.get("behind", [])}}
    for p in all_pages:
        extra[p["id"]] = {
            "code": page_code(p, source),
            "tests": tests(p, scanned[p["id"]]["tests"], source),
            "users": scanned[p["id"]]["users"],
            "elsewhere": scanned[p["id"]]["elsewhere"],
            "checkCode": {c["id"]: view(source, Span.parse(c["code"])) for c in p.get("checks", []) if c.get("code")},
            "findings": found.get(p["id"], []),
            "unshown": [],
            "mark": mark(p, facts),
        }
    for path, ranges in scan.unshown(book, facts, source).items():
        target = home(Span(path, ranges[0][0], ranges[-1][1]), all_pages)
        for a, b in ranges:
            extra[target]["unshown"].append(view(source, Span(path, a, b), context=1))
    shown_files = {Span.parse(r).path for p in all_pages for r in p.get("code", []) if Span.parse(r)}
    lanes = [{"layer": layer(s), "mark": mark(s, facts)} for s in book["journey"]]
    return {**book, "extra": extra, "lanes": lanes, "tools": tools, "rules": [] if tools else scan.written_rules(root, source),
            "totals": {**facts["totals"], "shown": len(shown_files)}}


def build(book_dir, root, saved, env):
    facts = gather.collect(saved["base"], root, env, saved.get("head"))
    source = Source(root, saved["base"], facts, env)
    book = load(book_dir)
    if saved.get("commit"):
        book.setdefault("meta", saved["commit"][:7])
    found, notes = problems(book, facts, source)
    if found:
        return found, notes
    for path, hidden, total in scan.mostly_hidden(book, facts, source):
        notes.append(f"{path}: {hidden} of its {total} changed lines are on no page and in no group: when they repeat "
                     "a pattern, show it once and put the rest in a group that names the pattern")
    blob = json.dumps(render_data(book, book_dir, facts, root, source), ensure_ascii=False).replace("</", "<\\/")
    book_dir.with_suffix(".html").write_text(TEMPLATE.read_text(encoding="utf-8").replace(DATA_SLOT, blob),
                                             encoding="utf-8")
    return [], notes


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("book_dir")
    ap.add_argument("--repo", help="the repo the book is about, when the book's folder is not inside it")
    args = ap.parse_args(argv)
    book_dir = Path(args.book_dir).resolve()
    root = gather.repo_root(args.repo, book_dir)
    saved = json.loads((book_dir / "facts.json").read_text(encoding="utf-8"))
    sys.stdout.reconfigure(encoding="utf-8")
    moved = gather.drift(saved, root)
    if moved:
        print(f"warning: {moved}")
    with gather.snapshot(root, gather.books_folder(book_dir, root)) as env:
        found, notes = build(book_dir, root, saved, env)
    if found:
        print("\n".join(found))
        return 1
    print(f"ok {book_dir.with_suffix('.html')}")
    for n in by_weight(notes):
        print(f"note: {n}")
    if not notes:
        print("no notes: every sentence has 20 words or fewer, and each page's code names one of its symbols")
    return 0


if __name__ == "__main__":
    sys.exit(main())
