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


def view(source, span):
    """The code behind a span: its diff when it holds changed lines, else its lines as they are now."""
    a, b = span.start, span.end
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


CONTEXT = 20  # lines of the file above and below each piece, folded: the reviewer opens them 10 at a time


def rows_between(source, path, lo, hi):
    """The rows of a file from line lo to line hi (as it is now): diff rows for a changed file, so a removed line
    near a piece shows too."""
    if lo > hi:
        return []
    if path in source.changed:
        return [[m, t, "" if m == "-" else pos] for m, t, pos in source.diff(path) if lo <= pos <= hi]
    return [[" ", t, lo + i] for i, t in enumerate((source.text(path) or [])[lo - 1:hi])]


def with_context(source, span, v):
    """The view, with up to CONTEXT lines of the file above and below it: the code around a piece that the reviewer
    may need to read it. A deleted file has no lines now, so its pieces get none."""
    if span.path in source.changed and source.changed[span.path]["status"] == "D":
        return v
    size = len(source.text(span.path) or [])
    a, b = max(span.start, 1), min(span.end, size)
    if a > 1:
        v["above"] = rows_between(source, span.path, max(1, a - CONTEXT), a - 1)
    if b < size:
        v["below"] = rows_between(source, span.path, b + 1, min(size, b + CONTEXT))
    return v


def merged(source, pieces):
    """Next pieces of the same file, each below the one before, become one piece with parts. A piece of changed
    comments stays apart, as it comes last. The lines between two parts become their context: all of them when the
    gap is small, else CONTEXT lines on each side and a count ("skip") of the lines the book leaves out."""
    groups = []
    for v, span in pieces:
        last = groups[-1] if groups else None
        prev = last and last["parts"][-1]
        if last and last["path"] == span.path and span.start > last["end"] and prev.get("comments") == v.get("comments"):
            gap = span.start - last["end"] - 1
            if gap <= 2 * CONTEXT:
                v.pop("above", None)
                prev["below"] = rows_between(source, span.path, last["end"] + 1, span.start - 1)
            else:
                prev["skip"] = gap - 2 * CONTEXT
            last["parts"].append(v)
            last["end"] = span.end
        else:
            groups.append({"path": span.path, "start": span.start, "end": span.end, "parts": [v]})
    out = []
    for g in groups:
        if len(g["parts"]) == 1:
            out.append(g["parts"][0])
            continue
        piece = {"ref": f"{g['path']}:{g['start']}-{g['end']}", "parts": g["parts"]}
        if all(p.get("comments") for p in g["parts"]):
            piece["comments"] = True
        out.append(piece)
    return out


def page_code(page, source):
    """The views of a page's code, each with what it does and the lines around it. The code that does the work comes
    first, and changed comments come last: the reviewer meets the behaviour before its description. Next pieces of
    the same file become one piece."""
    notes = page.get("does") or []
    views = []
    for i, ref in enumerate(page.get("code", [])):
        span = Span.parse(ref)
        v = with_context(source, span, view(source, span))
        if i < len(notes) and notes[i]:
            v["does"] = notes[i]
        if comments_only(v):
            v["comments"] = True
        views.append((v, span))
    return merged(source, [x for x in views if not x[0].get("comments")] + [x for x in views if x[0].get("comments")])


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
    extra = {"behind": {"findings": found.get("behind", [])}}
    for p in all_pages:
        extra[p["id"]] = {
            "code": page_code(p, source),
            "tests": tests(p, scanned[p["id"]]["tests"], source),
            "users": scanned[p["id"]]["users"],
            "elsewhere": scanned[p["id"]]["elsewhere"],
            "checkCode": {c["id"]: view(source, Span.parse(c["code"])) for c in p.get("checks", []) if c.get("code")},
            "findings": found.get(p["id"], []),
            "mark": mark(p, facts),
        }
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
    for path, ranges in scan.unshown(book, facts, source).items():
        if not any(f.startswith(f"{path}: ") for f in found):
            found += [f"{path}:{a}-{b}: changed, but no page shows it and no group explains it" for a, b in ranges]
    if found:
        return found, notes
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
