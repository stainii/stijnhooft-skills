"""The book as data: loading book.json, walking its pages and references, and checking it against the change."""
import json
import re

from source import Span, ranges

REQUIRED = ["title", "why", "cover", "retell"]
LANGS = {"en", "nl"}  # the languages template.html has its own words in
PLAN_STATES = ["done", "this", "next", "later"]
RESERVED = {"cover", "new", "behind", "end"}  # the pages every book has; a page, branch or review point with one of these ids is lost
TRY_IT = {"do": "say what the reviewer does", "expect": "say what the reviewer sees"}  # each scenario needs both
DIFFERENCE = {"moment": "name the moment of the journey", "before": "say what happened on the target branch",
              "after": "say what happens after this change"}  # each row needs all three
DIFFERS = {"why": "say why the behaviour changed", "page": "name the page where it happens"}  # each "yes" needs both
SENTENCE = re.compile(r"[^.!?]+[.!?]+(?=\s|$)")
LONG_SENTENCE = 20  # WRITING.md
WORDS = {4: "four", 6: "six", 8: "eight", 10: "ten"}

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
    return normalize(json.loads((book_dir / "book.json").read_text(encoding="utf-8")))


def normalize(book):
    """One journey for the scripts and the page: a book with lines has their journeys end to end, each stop marked
    with its line, and "lines" becomes where each one starts and ends. A book with one journey is one line."""
    if "lines" not in book:
        if "heart" not in book or "journey" not in book:
            return book
        book["lines"] = [{"id": None, "name": None, "answer": book["cover"].get("answer"), "heart": book["heart"],
                          "journey": book["journey"], "branches": book.get("branches", [])}]
        book["multi"] = False
    else:
        book["multi"] = True
    journey, branches, meta = [], [], []
    for n, line in enumerate(book["lines"]):
        stops = line.get("journey") or []
        for stop in stops:
            stop["line"] = n
        for b in line.get("branches", []):
            b["line"] = n
            for p in b.get("pages", []):
                p["line"] = n
        meta.append({"id": line.get("id"), "name": line.get("name"), "answer": line.get("answer"),
                     "heart": line.get("heart"), "from": len(journey), "to": len(journey) + len(stops)})
        journey += stops
        branches += line.get("branches", [])
    book.update(journey=journey, branches=branches, lines=meta, heart=meta[0]["heart"] if meta else None)
    for page in pages(book):
        _split_code(page)
    return book


def _split_code(page):
    """A page's code may be a Ref, or {at, does}: what those lines do. The scripts read code as Refs, and the page
    shows each note in "does", in the same order."""
    code = page.get("code") or []
    refs = [c.get("at") if isinstance(c, dict) else c for c in code]
    notes = [c.get("does") if isinstance(c, dict) else None for c in code]
    page["code"] = refs
    if any(notes):
        page["does"] = notes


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


def group_spans(book):
    """The parts of files a group explains: its "path:from-to" entries. The other entries are globs."""
    return [Span.parse(m) for g in book.get("groups", []) for m in g.get("match", []) if Span.parse(m)]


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
    if "lines" not in book:
        missing += [k for k in ("heart", "journey") if k not in book]
    if missing:
        return [f"book.json: missing {', '.join(missing)} (see book.schema.ts)"], notes

    if book.get("lang", "en") not in LANGS:
        out.append(f"lang: {book['lang']!r}: use one of {', '.join(sorted(LANGS))}")
    if "plan" in book:
        _plan(book["plan"], out)

    all_pages = pages(book)
    ids = [p.get("id") for p in all_pages] + [b.get("id") for b in book.get("branches", [])]
    if book.get("multi"):
        ids += [line.get("id") for line in book["lines"]]
        _lines(book, all_pages, out)
    checks = [c for p in all_pages for c in p.get("checks", [])]
    ids += [c.get("id") for c in checks]
    for i in sorted({i for i in ids if ids.count(i) > 1}):
        out.append(f"id {i!r} is used twice")
    for i in sorted({i for i in ids if i in RESERVED}):
        out.append(f"id {i!r} is the book's own page: pick another id")
    page_ids = {p.get("id") for p in all_pages}
    if not book.get("multi") and book["heart"] not in page_ids:
        out.append(f"heart: {book['heart']!r} is not a page")
    for b in book.get("branches", []):
        if b.get("from") not in page_ids:
            out.append(f"branch {b.get('id')}: from {b.get('from')!r}, which is not a page")
        if not b.get("pages"):
            out.append(f"branch {b.get('id')}: no pages")
    known = {f["path"] for f in facts["files"]} | {f.get("old_path") for f in facts["files"]}
    for stop in book["journey"] + [g for b in book.get("branches", []) for g in b.get("gone", [])]:
        if "grey" in stop:
            _place(stop.get("at"), f"grey stop {stop['grey']!r}", source, out)
        if "gone" in stop:
            if stop.get("was") not in known:
                out.append(f"gone stop {stop['gone']!r}: was {stop.get('was')!r}, which is not a changed, moved or deleted file")

    check_ids = {c.get("id") for c in checks}
    for p in all_pages:
        where = f"page {p.get('id')}"
        if not p.get("code"):
            out.append(f"{where}: no code: name the changed lines this page is about")
        placed = [ref for ref in p.get("code", []) if not _place(ref, f"{where} code", source, out)]
        if placed and not any(_names(ref, p.get("symbols"), source) for ref in placed):
            notes.append(f"{where}: none of its code holds the page's symbols ({', '.join(p['symbols'])}): "
                         "check the lines")
        _misses_change(p, where, source, out)
        _shares_lines(placed, where, out)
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
        said = p.get("does") or []
        for i, ref in enumerate(p.get("code", [])):
            if not (i < len(said) and said[i]):
                out.append(f"{where} code {ref}: say what these lines do ({{\"at\", \"does\"}}), so the reviewer can "
                           "tie the code to the page")
        if len(sentences(p.get("sub"))) > 2:
            notes.append(f"{where}: the line under the title has more than two sentences")
        _long(prose(p), where, notes)

    for n, t in enumerate(book.get("tryIt", []), 1):
        for k, hint in TRY_IT.items():
            if not t.get(k):
                out.append(f"tryIt {n}: no {k}: {hint}")
        if t.get("page") and t["page"] not in page_ids:
            out.append(f"tryIt {n}: page {t['page']!r} is not a page")

    for n, d in enumerate(book.get("differences", []), 1):
        for k, hint in DIFFERENCE.items():
            if not d.get(k):
                out.append(f"differences {n}: no {k}: {hint}")
        if not isinstance(d.get("differs"), bool):
            out.append(f"differences {n}: differs {d.get('differs')!r}: use true or false")
        for k, hint in DIFFERS.items():
            if d.get("differs") and not d.get(k):
                out.append(f"differences {n}: differs, but no {k}: {hint}")
        if d.get("page") and d["page"] not in page_ids:
            out.append(f"differences {n}: page {d['page']!r} is not a page")
    _long([d.get(k) for d in book.get("differences", []) for k in [*DIFFERENCE, "why"]],
          "differences", notes)

    cover = book["cover"]
    _long([cover.get("title"), cover.get("text"), cover.get("answer"), (book.get("plan") or {}).get("next"), book["retell"]]
          + [n.get("text") for n in book.get("news", [])] + [g.get("text") for g in book.get("groups", [])]
          + [t.get(k) for t in book.get("tryIt", []) for k in TRY_IT]
          + [line.get("answer") for line in book.get("lines", [])], "cover, news, groups, tryIt or retell", notes)
    if len(sentences(book["cover"].get("answer"))) > 1:
        notes.append("cover: the answer has more than one sentence")
    most = max(4, 2 * len(book["lines"])) if book.get("multi") else 4
    if len(sentences(book["retell"])) > most:
        out.append(f"retell: more than {WORDS.get(most, most)} sentences")

    shown = {Span.parse(r).path for p in all_pages for r in code_refs(p) if Span.parse(r)}
    shown |= {Span.parse(s["at"]).path for s in book["journey"] if "grey" in s and Span.parse(s.get("at"))}
    for g in book.get("groups", []):
        for ref in g.get("match", []):
            if Span.parse(ref):
                _place(ref, f"group {g.get('name')!r}", source, out)
    shown |= {s.path for s in group_spans(book)}
    grouped = [g.get("match", []) for g in book.get("groups", [])]
    for f in facts["files"]:
        path = f["path"]
        if path in shown or f["tier"] == "skip" or any(matches(m, path) for m in grouped):
            continue
        out.append(f"{path}: changed, but no page shows it and no group explains it")
    return out, notes


def prose(page):
    """Every text on a page that a reader reads as sentences."""
    out = [page.get(k) for k in ("kick", "title", "sub", "bn")] + list(page.get("does") or [])
    out += [(page.get("contract") or {}).get("label")]
    for w in page.get("why", []):
        out += [w.get("title"), w.get("text")] + list(w.get("alternatives") or [])
    out += [t.get("proves") for t in page.get("tests", [])] + [u.get("text") for u in page.get("untested", [])]
    for c in page.get("checks", []):
        out += [c.get("title"), c.get("text"), c.get("ask")] + [st.get("text") for st in c.get("steps", [])]
        out += [(c.get(k) or {}).get("text") for k in ("says", "does")]
    return out


STYLE = ": a sentence of "  # marks a sentence-length note: style, shown after the notes about what the book says


def by_weight(notes):
    """The notes about what the book shows first, the sentence-length notes last: those are many and matter less."""
    return sorted(notes, key=lambda n: STYLE in n)


def _long(texts, where, notes):
    """A note per sentence longer than WRITING.md allows."""
    for text in texts:
        for s in sentences(text if isinstance(text, str) else None):
            if len(s.split()) > LONG_SENTENCE:
                notes.append(f"{where}{STYLE}{len(s.split())} words: {s.strip()[:60]}...")


def _plan(plan, out):
    """The plan this change is one step of: each item in a known state, exactly one of them this change, and a link
    only to a web address (the page makes it a link)."""
    items = plan.get("items") or []
    if sum(1 for i in items if i.get("state") == "this") != 1:
        out.append('plan: mark exactly one item "state": "this": the step this change is')
    for item in items:
        where = f"plan item {item.get('name')!r}"
        if not item.get("name"):
            out.append("plan item: no name")
        if item.get("state") not in PLAN_STATES:
            out.append(f"{where}: state {item.get('state')!r}: use one of {', '.join(PLAN_STATES)}")
        if item.get("link") and not re.match(r"https?://", item["link"]):
            out.append(f"{where}: link {item['link']!r}: give an http(s) address")


def _lines(book, all_pages, out):
    """Each line has a name, an answer, a journey and its own heart; a branch forks from its own line. Three lines
    or more is probably more than one change: a review point of kind "split" must ask."""
    for line in book["lines"]:
        where = f"line {line.get('id')}"
        for k in ("id", "name", "answer", "heart"):
            if not line.get(k):
                out.append(f"{where}: missing {k}")
        if line["from"] == line["to"]:
            out.append(f"{where}: an empty journey")
        own = {s.get("id") for s in book["journey"][line["from"]:line["to"]] if is_page(s)}
        own |= {p.get("id") for b in book["branches"] if b.get("line") == book["lines"].index(line) for p in b.get("pages", [])}
        if line.get("heart") and line["heart"] not in own:
            out.append(f"{where}: heart {line['heart']!r} is not a page of this line")
    for b in book["branches"]:
        line = book["lines"][b["line"]]
        if b.get("from") not in {s.get("id") for s in book["journey"][line["from"]:line["to"]]}:
            out.append(f"branch {b.get('id')}: forks from {b.get('from')!r}, which is not on line {line.get('id')}")
    if len(book["lines"]) == 1:
        out.append("lines: only one line: write heart and journey instead")
    if len(book["lines"]) > 2 and not any("split" in (c.get("kind") or "") for p in all_pages for c in p.get("checks", [])):
        out.append(f"lines: {len(book['lines'])} journeys that do not meet: add a review point of kind \"split\" "
                   "that asks whether to split this change")


def _place(ref, where, source, out):
    """Adds the problem when the ref does not point inside an existing file, and returns whether it did."""
    span = Span.parse(ref)
    if not span:
        out.append(f"{where}: {ref!r} needs line numbers: path:line or path:from-to")
        return True
    problem = source.place_problem(span)
    if problem:
        out.append(f"{where}: {problem}")
    return bool(problem)


def _misses_change(page, where, source, out):
    """A page that shows a changed file must show some of its change: code that holds only unchanged lines (or only
    changed imports) there is a guessed range. Unchanged context is fine beside a piece that holds a change."""
    spans = {}
    for ref in page.get("code", []):
        span = Span.parse(ref)
        if span and span.path in source.changed and source.changed[span.path]["status"] != "D":
            spans.setdefault(span.path, []).append(span)
    for path, found in spans.items():
        changed = source.changed_lines(path)
        if changed and not any(s.start <= n <= s.end for s in found for n in changed):
            at = ", ".join(f"{s.start}-{s.end}" for s in found)
            where_changed = ", ".join(f"{a}-{b}" for a, b in ranges(changed))
            out.append(f"{where}: {path}:{at} contains no changed line: its change is at {where_changed}")


def _shares_lines(refs, where, out):
    """Two pieces of one page must not hold the same line: the page would show that line twice."""
    spans = [Span.parse(r) for r in refs]
    for i, a in enumerate(spans):
        for b in spans[i + 1:]:
            lo, hi = max(a.start, b.start), min(a.end, b.end)
            if a.path == b.path and lo <= hi:
                shared = f"line {lo}" if lo == hi else f"lines {lo}-{hi}"
                out.append(f"{where}: {a.path}:{a.start}-{a.end} and {b.path}:{b.start}-{b.end} share {shared}: "
                           "show each line once: shorten one piece, or join them into one")


def _names(ref, symbols, source):
    """Whether the lines of a ref name one of the symbols, or the page has none to check: a ref that names none is
    probably the wrong lines."""
    if not symbols:
        return True
    span = Span.parse(ref)
    text = "\n".join(span.lines_of(source.text(span.path) or []))
    return any(re.search(rf"(?<![\w$]){re.escape(sym)}(?![\w$])", text) for sym in symbols)
