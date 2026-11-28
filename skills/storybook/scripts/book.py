"""The book as data: loading book.json, walking its pages and references, and checking it against the change."""
import json
import re

from source import Span

REQUIRED = ["title", "why", "cover", "heart", "journey", "retell"]
RESERVED = {"cover", "new", "behind", "end"}  # the pages every book has; a page, branch or review point with one of these ids is lost
SENTENCE = re.compile(r"[^.!?]+[.!?]+(?=\s|$)")
LONG_SENTENCE = 25

# A guess at the layer of the code, from its path. The agent's "layer" beats it. First choice: the folder closest to
# the file whose name is a layer word, as the repo spells it ("repository", "scheduler"). Else the first match below.
LAYER_FOLDER = re.compile(r"ui|frontend|components|pages|views|api|rest|controllers?|resources?|endpoints?|routes|graphql|web"
                          r"|services?|application|usecases?|scheduler|jobs?|eventlisteners?|listeners?|handlers?"
                          r"|persistence|repository|repositories|dao|db|store|domain|model|core|entities"
                          r"|migrations?|flyway|liquibase|changelog|docs?|tests?", re.I)
ACRONYMS = {"ui": "UI", "api": "API", "rest": "REST", "graphql": "GraphQL", "db": "DB"}
LAYERS = [
    ("Tests", re.compile(r"(^|/)(tests?|__tests__|spec)/|(Test|Tests|IT|Spec)\.\w+$|[._](test|spec)\.\w+$|(^|/)test_[^/]+$")),
    ("Docs", re.compile(r"(^|/)docs?/|\.(md|adoc|rst)$")),
    ("Database", re.compile(r"(^|/)(migrations?|flyway|liquibase|changelog)/|\.sql$")),
    ("UI", re.compile(r"(^|/)(ui|frontend|components|pages|views|templates|static)/|\.(tsx|jsx|vue|svelte|css|scss|html)$")),
    ("API", re.compile(r"(^|/)(api|rest|controllers?|resources?|endpoints?|routes|graphql|web|dto|mappers?)/"
                       r"|(Controller|Resource|Endpoint|Dto|DTO|Mapper)\.\w+$")),
    ("Service", re.compile(r"(^|/)(services?|application|usecases?|scheduler|eventlisteners?|handlers?)/|(Service|Handler)\.\w+$")),
    ("Database", re.compile(r"(^|/)(persistence|repository|repositories|dao|db|store)/|(Repository|Dao|Entity)\.\w+$")),
    ("Domain", re.compile(r"(^|/)(domain|model|core|entities)/")),
    ("Config", re.compile(r"\.(ya?ml|toml|properties|ini|gradle|cfg|conf)$|(^|/)(pom\.xml|package\.json|Dockerfile)$")),
]


def load(book_dir):
    return json.loads((book_dir / "book.json").read_text(encoding="utf-8"))


def is_page(stop):
    """A journey stop is a page, a grey stop (unchanged), or a gone stop (the journey no longer passes it)."""
    return "grey" not in stop and "gone" not in stop


def pages(book):
    """Every page: the journey's pages in order, then each branch's pages."""
    out = [p for p in book.get("journey", []) if is_page(p)]
    for b in book.get("branches", []):
        out += b.get("pages", [])
    return out


def code_refs(page):
    """Every reference a page makes into the code."""
    refs = list(page.get("code", []))
    refs += [t["at"] for t in page.get("tests", []) if t.get("at")]
    refs += [c["code"] for c in page.get("checks", []) if c.get("code")]
    refs += [w["proof"] for w in page.get("why", []) if Span.parse(w.get("proof"))]
    return refs


def guess_layer(path):
    for folder in reversed((path or "").split("/")[:-1]):
        if LAYER_FOLDER.fullmatch(folder):
            return ACRONYMS.get(folder.lower(), folder[:1].upper() + folder[1:])
    return next((name for name, rx in LAYERS if rx.search(path or "")), "Other")


def stop_path(stop):
    """The file a stop is about: a page's first code, a grey stop's code, a gone stop's old file."""
    span = Span.parse((stop.get("code") or [None])[0] if is_page(stop) else stop.get("at"))
    return span.path if span else stop.get("was")


def layer(stop):
    return stop.get("layer") or guess_layer(stop_path(stop))


def mark(stop, facts):
    """What the change did to a stop: added (all its files are new), changed, same (grey) or removed (gone)."""
    if "grey" in stop:
        return "same"
    if "gone" in stop:
        return "removed"
    status = {f["path"]: f["status"] for f in facts["files"]}
    files = {Span.parse(r).path for r in stop.get("code", []) if Span.parse(r)}
    return "added" if files and all(status.get(f) == "A" for f in files) else "changed"


def matches(patterns, path):
    return any(re.fullmatch(_glob(p), path) for p in patterns)


def _glob(pattern):
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return out


def sentences(text):
    text = re.sub(r"`[^`]*`", "x", text or "")
    found = SENTENCE.findall(text)
    return found or ([text] if text.strip() else [])


def problems(book, facts, source):
    """Everything that stops the build: (problems, notes). Notes are WRITING.md guidelines the book breaks."""
    out, notes = [], []
    missing = [k for k in REQUIRED if k not in book]
    if missing:
        return [f"book.json: missing {', '.join(missing)} (see book.schema.ts)"], notes

    all_pages = pages(book)
    ids = [p.get("id") for p in all_pages] + [b.get("id") for b in book.get("branches", [])]
    checks = [c for p in all_pages for c in p.get("checks", [])]
    ids += [c.get("id") for c in checks]
    for i in sorted({i for i in ids if ids.count(i) > 1}):
        out.append(f"id {i!r} is used twice")
    for i in sorted({i for i in ids if i in RESERVED}):
        out.append(f"id {i!r} is the book's own page: pick another id")
    page_ids = {p.get("id") for p in all_pages}
    if book["heart"] not in page_ids:
        out.append(f"heart: {book['heart']!r} is not a page")
    for b in book.get("branches", []):
        if b.get("from") not in page_ids:
            out.append(f"branch {b.get('id')}: from {b.get('from')!r}, which is not a page")
        if not b.get("pages"):
            out.append(f"branch {b.get('id')}: no pages")
    for stop in book["journey"]:
        if "grey" in stop:
            _place(stop.get("at"), f"grey stop {stop['grey']!r}", source, out)
        if "gone" in stop:
            known = {f["path"] for f in facts["files"]} | {f.get("old_path") for f in facts["files"]}
            if stop.get("was") not in known:
                out.append(f"gone stop {stop['gone']!r}: was {stop.get('was')!r}, which is not a changed, moved or deleted file")

    check_ids = {c.get("id") for c in checks}
    for p in all_pages:
        where = f"page {p.get('id')}"
        if not p.get("code"):
            out.append(f"{where}: no code: name the changed lines this page is about")
        for ref in p.get("code", []):
            _place(ref, f"{where} code", source, out)
        for t in p.get("tests", []):
            _place(t.get("at"), f"{where} test", source, out)
        for c in p.get("checks", []):
            if c.get("code"):
                _place(c["code"], f"{where} check {c.get('id')}", source, out)
            if c.get("sev") != "ok" and not c.get("ask"):
                out.append(f"{where} check {c.get('id')}: no ask: end on the reviewer's decision")
        for w in p.get("why", []):
            if Span.parse(w.get("proof")):
                _place(w["proof"], f"{where} why {w.get('title')!r}", source, out)
            elif not w.get("proof") and not w.get("claim"):
                out.append(f"{where} why {w.get('title')!r}: give its proof, or mark it \"claim\": true")
        for u in p.get("untested", []):
            if u.get("pin") and u["pin"] not in check_ids:
                out.append(f"{where} untested {u.get('what')!r}: pin {u['pin']!r} is not a review point")
        if len(sentences(p.get("sub"))) > 2:
            notes.append(f"{where}: the line under the title has more than two sentences")
        for text in [p.get("title"), p.get("sub")] + [w.get("text") for w in p.get("why", [])]:
            for s in sentences(text):
                if len(s.split()) > LONG_SENTENCE:
                    notes.append(f"{where}: a sentence of {len(s.split())} words: {s.strip()[:60]}...")

    if len(sentences(book["cover"].get("answer"))) > 1:
        notes.append("cover: the answer has more than one sentence")
    if len(sentences(book["retell"])) > 4:
        out.append("retell: more than four sentences")

    shown = {Span.parse(r).path for p in all_pages for r in code_refs(p) if Span.parse(r)}
    shown |= {Span.parse(s["at"]).path for s in book["journey"] if "grey" in s and Span.parse(s.get("at"))}
    grouped = [g.get("match", []) for g in book.get("groups", [])]
    for f in facts["files"]:
        path = f["path"]
        if path in shown or f["tier"] == "skip" or any(matches(m, path) for m in grouped):
            continue
        out.append(f"{path}: changed, but no page shows it and no group explains it")
    return out, notes


def _place(ref, where, source, out):
    span = Span.parse(ref)
    if not span:
        out.append(f"{where}: {ref!r} needs line numbers: path:line or path:from-to")
        return
    problem = source.place_problem(span)
    if problem:
        out.append(f"{where}: {problem}")
