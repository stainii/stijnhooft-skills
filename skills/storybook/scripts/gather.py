#!/usr/bin/env python3
"""Collect the mechanical facts of a change set into <book-dir>/facts.json.

usage: gather.py <book-dir> (--base <rev> | --ticket | --against <branch>) [--head <rev>] [--repo <path>] [--new]
"""
import argparse
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path


def git(*args, cwd=".", env=None):
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


def git_succeeds(*args, cwd="."):
    """Whether a git command exits 0: for questions such as "does this commit exist?"."""
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True).returncode == 0


def churn(f):
    """Lines changed in a file (or anything else carrying add and del counts)."""
    return f["add"] + f["del"]


@contextmanager
def snapshot(root, exclude=None):
    """An env for git with a throwaway copy of the index that also holds the untracked files (intent-to-add),
    so a move nobody staged still reads as a rename, and the real index stays as it was."""
    tmp = tempfile.mkdtemp(prefix="storybook-")
    index = Path(tmp) / "index"
    real = Path(root) / git("rev-parse", "--git-path", "index", cwd=root).strip()
    if real.is_file():
        shutil.copy2(real, index)  # keep its mtime, or git trusts stat data it should re-check (racy git)
    env = {**os.environ, "GIT_INDEX_FILE": str(index)}
    try:
        untracked = [p for p in git("ls-files", "--others", "--exclude-standard", "-z", cwd=root).split("\0")
                     if p and not (exclude and (p + "/").startswith(exclude + "/"))]
        for i in range(0, len(untracked), 500):
            git("add", "--intent-to-add", "--", *untracked[i:i + 500], cwd=root, env=env)
        yield env
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# First guesses only: a read file needs a page, a skim or skip file may sit in a group.
LOCKFILE = re.compile(r"(^|/)(package-lock\.json|pnpm-lock\.yaml|go\.sum)$|\.lock$")
GENERATED = re.compile(r"(^|/)(generated|gen|dist|build|target|vendor|node_modules|__snapshots__)/"
                       r"|\.(min\.js|map|snap)$")
TEST = re.compile(r"(^|/)(tests?|__tests__|spec|testdata|fixtures?)/|(Test|Tests|IT|Spec)\.\w+$"
                  r"|[._-](test|spec)\.\w+$|(^|/)test_[^/]+$|_test\.\w+$")
SKIM = re.compile(r"\.(md|adoc|rst|txt|ya?ml|json|toml|properties|ini|xml|gradle|cfg|conf)$"
                  r"|(^|/)docs?/|(Dto|DTO)\.\w+$")
# Text that is behaviour, though it looks like a doc: the prompts an AI app sends. A change there changes what the
# app does, as code would.
PROMPT = re.compile(r"(^|/)(prompts?|ai|llm)/[^/]+\.(txt|md|j2|jinja2?|mustache|hbs|tmpl|st)$"
                    r"|(^|/)[^/]*prompt[^/]*\.(txt|md|j2|jinja2?|mustache|hbs|tmpl|st)$|\.prompt$", re.I)


def tier(f):
    """read (logic, prompts, request and response contracts), skim (tests, DTOs, config, docs), skip (generated,
    deleted, moved unchanged)."""
    p = f["path"]
    if f["status"] == "D" or f.get("binary") or GENERATED.search(p) or LOCKFILE.search(p) \
            or (f["status"] in "RC" and f["add"] == f["del"] == 0):
        return "skip"
    if TEST.search(p):
        return "skim"
    if PROMPT.search(p) and not re.search(r"(^|/)docs?/", p):
        return "read"
    if SKIM.search(p):
        return "skim"
    return "read"


def changed_files(base, cwd, env, head=None):
    """Every file that differs between <base> and <head>, or the working tree as the snapshot index sees it."""
    ends = [base] + ([head] if head else [])
    counts = dict(_numstat(ends, cwd, env))
    files = []
    for st, old, path in _name_status(ends, cwd, env):
        add, dele = counts.get(path) or (0, 0)
        f = {"path": path, "status": st[0], "add": add, "del": dele}
        if old:
            f["old_path"], f["sim"] = old, int(st[1:])
        if path in counts and counts[path] is None:
            f["binary"] = True
        files.append(f)
    return files


def _numstat(ends, cwd, env):
    """(path, (added, deleted)); a rename comes as "a\td\t" followed by old and new path."""
    out = git("diff", "--numstat", "-z", "-M", "-C", *ends, cwd=cwd, env=env).split("\0")
    i = 0
    while i < len(out) - 1:
        add, dele, path = out[i].split("\t")
        i += 1
        if not path:
            path, i = out[i + 1], i + 2
        yield path, None if add == "-" else (int(add), int(dele))


def _name_status(ends, cwd, env):
    """(status, old path or None, path); R and C carry a similarity and two paths."""
    out = git("diff", "--name-status", "-z", "-M", "-C", *ends, cwd=cwd, env=env).split("\0")
    i = 0
    while i < len(out) - 1:
        st = out[i]
        if st[0] in "RC":
            yield st, out[i + 1], out[i + 2]
            i += 3
        else:
            yield st, None, out[i + 1]
            i += 2


def default_branch(root):
    try:
        return git("symbolic-ref", "--short", "refs/remotes/origin/HEAD", cwd=root).strip()
    except subprocess.CalledProcessError:
        pass
    for name in ("main", "master", "develop"):
        if git_succeeds("rev-parse", "--verify", "-q", name, cwd=root):
            return name
    sys.exit("gather.py: no default branch found (origin/HEAD, main, master, develop); pass --base")


def is_ancestor(a, b, root):
    return git_succeeds("merge-base", "--is-ancestor", a, b, cwd=root)


def rev(name, root):
    """The sha a name points at, or None."""
    try:
        return git("rev-parse", "--verify", "-q", name, cwd=root).strip()
    except subprocess.CalledProcessError:
        return None


def other_work(base, against, root, head="HEAD"):
    """Work from other branches between the base and the head, which the change would wrongly take in: a branch this one
    builds on (its fork point with HEAD lies past the base), or a merge of commits the base does not hold. This
    branch with its remote copies, the compared branch, a branch built on top of HEAD, and a pull from the upstream
    do not count."""
    head, up = rev(head, root), rev("@{upstream}", root)
    remotes = set(git("remote", cwd=root).split())

    def branch(ref):  # origin/feature/a and feature/a are one branch
        remote, _, rest = ref.partition("/")
        return rest if remote in remotes and rest else ref

    skip = branch(against)
    refs = git("for-each-ref", "--no-merged", base, "--format=%(objectname) %(refname:short) %(refname:rstrip=-2)",
               "refs/heads", "refs/remotes", cwd=root).split()
    rows = list(zip(refs[0::3], refs[1::3], refs[2::3]))
    local = {name for _, name, kind in rows if kind == "refs/heads"}
    parents = {}
    for sha, name, kind in rows:
        if sha == head or name.endswith("/HEAD") or branch(name) == skip \
                or (kind == "refs/remotes" and branch(name) in local):
            continue
        fork = git("merge-base", sha, head, cwd=root).strip()
        if fork != head and not is_ancestor(fork, base, root):
            parents[name] = sha
    merges = []
    for line in git("log", "--merges", "--format=%H %P", f"{base}..{head}", cwd=root).splitlines():
        merge, _, *merged = line.split()
        if any(not is_ancestor(p, base, root) and not (up and is_ancestor(p, up, root))
               and not any(is_ancestor(p, tip, root) for tip in parents.values()) for p in merged):
            merges.append(f"merge {merge[:12]} ({git('log', '-1', '--format=%s', merge, cwd=root).strip()})")
    return sorted(parents) + merges


SUGGESTED_GROUPS = [  # files that rarely need a word of their own
    ("Docs", "skim", re.compile(r"^docs?/"), lambda p: p.split("/", 1)[0] + "/**"),
    ("Lockfiles", "skip", LOCKFILE,
     lambda p: "**/" + p.rsplit("/", 1)[-1]),
]


def suggested_groups(files):
    out = []
    for name, group_tier, rx, pattern in SUGGESTED_GROUPS:
        match = sorted({pattern(f["path"]) for f in files if rx.search(f["path"])})
        if match:
            out.append({"name": name, "match": match, "tier": group_tier})
    return out


def merging(tip, against, root):
    """The merge commit on <against> that brought <tip> in from a branch, or None: a fresh branch with work nobody
    committed yet has its merge-base at its tip too, but its tip sits on <against> itself."""
    for line in git("rev-list", "--first-parent", "--merges", "--parents", "--reverse", f"{tip}..{against}",
                    cwd=root).splitlines():
        merge, first, *others = line.split()
        if not is_ancestor(tip, first, root) and any(is_ancestor(tip, o, root) for o in others):
            return merge
    return None


def repo_root(repo, book_dir):
    """The repo the book is about: --repo when given, else the repo that holds the book's folder."""
    where = Path(repo).resolve() if repo else Path(book_dir).resolve().parent
    return Path(git("rev-parse", "--show-toplevel", cwd=where).strip())


def drift(saved, root):
    """A warning when the code moved on since gather.py ran: a new commit puts every ref of the book in doubt. None
    for a book at a fixed --head, or when nothing moved."""
    was = saved.get("commit")
    if saved.get("head") or not was:
        return None
    now = rev("HEAD", root)
    if now == was:
        return None
    return (f"book built against {was[:12]}, head is now {now[:12]}: refs may have drifted. Check each page's code, "
            f"or run gather.py again")


def books_folder(book_dir, root):
    """The folder holding every book and its output, relative to the repo: never part of the change."""
    try:
        return Path(book_dir).resolve().parent.relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return None


def claim(book_dir):
    """A folder no other book uses: <book-dir>, else <book-dir>-2, -3 and on. A book uses its folder and its .html
    file. mkdir creates the folder or fails. So two sessions that start at once never get the same folder."""
    for n in itertools.count(1):
        folder = book_dir if n == 1 else book_dir.with_name(f"{book_dir.name}-{n}")
        if folder.with_suffix(".html").exists():
            continue
        try:
            folder.mkdir(parents=True)
            return folder
        except FileExistsError:
            pass


def collect(base, root, env, head=None):
    """The facts a book is built on; build.py calls this too, so the checks see the code as it is now. Without a
    head, "now" is the working tree."""
    files = changed_files(base, root, env, head)
    totals = {"files": len(files), "add": 0, "del": 0, "read": 0, "skim": 0, "skip": 0}
    for f in files:
        f["tier"] = tier(f)
        totals["add"] += f["add"]
        totals["del"] += f["del"]
        totals[f["tier"]] += churn(f)
    return {"base": base, "head": head, "files": files, "totals": totals, "groups": suggested_groups(files)}


def hunks(facts, root, env):
    """Each read file's changed lines as ranges ("changed"), from the diff: the line numbers a page can point at.
    Imports, blank lines and lone brackets are left out, as build.py leaves them out: a page that shows only those
    shows no change."""
    from source import Source, ranges  # source.py builds on this module
    source = Source(root, facts["base"], facts, env)
    for f in facts["files"]:
        if f["tier"] == "read":
            f["changed"] = ranges(source.changed_lines(f["path"]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("book_dir")
    scope = ap.add_mutually_exclusive_group(required=True)
    scope.add_argument("--base", help="session scope: the commit the session started from")
    scope.add_argument("--ticket", action="store_true", help="the branch since its merge-base with the default branch")
    scope.add_argument("--against", help="the branch since its merge-base with this one: for a branch built on another")
    ap.add_argument("--head", help="the end of the change, when it is not the working tree: a commit, branch or merge")
    ap.add_argument("--repo", help="the repo the change is in, when it is not the current folder's")
    ap.add_argument("--new", action="store_true",
                    help="start a new book: when another book uses <book-dir>, take <book-dir>-2, -3 and on")
    args = ap.parse_args(argv)
    out = Path(args.book_dir).resolve()
    root = Path(git("rev-parse", "--show-toplevel", cwd=args.repo or ".").strip())
    head = rev(args.head, root) if args.head else None
    if args.head and not head:
        sys.exit(f"gather.py: --head {args.head}: no such commit")
    against = default_branch(root) if args.ticket else args.against
    if against:
        args.base = git("merge-base", against, head or "HEAD", cwd=root).strip()
        merge = args.base == rev(head or "HEAD", root) and merging(args.base, against, root)
        if merge:
            sys.exit(f"gather.py: this branch is already merged into {against}, by {merge[:12]}. Compare the merge "
                     f"with its first parent: --base {merge[:12]}^ --head {merge[:12]}")
    elif not rev(args.base, root):
        sys.exit(f"gather.py: --base {args.base}: no such commit")
    args.base = rev(args.base, root)
    with snapshot(root, books_folder(out, root)) as env:
        facts = collect(args.base, root, env, head)
        hunks(facts, root, env)
    facts["against"] = against
    facts["commit"] = head or rev("HEAD", root)  # what the refs are true for: build.py warns when HEAD moves on
    if against:
        facts["otherWork"] = other_work(args.base, against, root, head or "HEAD")
    facts["confirmed"] = not args.ticket
    if args.new:
        out = claim(out)  # only now: a run that fails leaves no empty folder to claim
    out.mkdir(parents=True, exist_ok=True)
    (out / "facts.json").write_text(json.dumps(facts, indent=1), encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"book {out}")
    print(summary(facts, out / "facts.json"))


def summary(facts, path):
    """What the agent needs to plan, in a few lines; the full list stays in facts.json.

    With --ticket the base is a guess, so the files to read wait until the user confirms it: a wrong base means a
    wrong book."""
    t, files = facts["totals"], facts["files"]
    count = lambda st: sum(f["status"] == st for f in files)
    base, tip = facts["base"][:12], (facts.get("head") or "")[:12]
    head = f" --head {tip}" if tip else ""
    lines = [f"{path}", f"base {base}" + (f" (merge-base with {facts['against']})" if facts.get("against") else "")
             + f" · head {tip or 'the working tree'}"]
    if facts.get("otherWork"):
        lines.append(f"CHECK BASE: holds work from other branches: {'; '.join(facts['otherWork'])}. Ask the user what "
                     f"to compare with.")
    lines += [f"{t['files']} files, +{t['add']} -{t['del']} · read {t['read']} · skim {t['skim']} · skip {t['skip']}",
              f"added {count('A')} · deleted {count('D')} · renamed {count('R')} · copied {count('C')}"]
    if not facts["confirmed"]:
        lines.append(f"UNCONFIRMED BASE: confirm it with the user, then run again with --base {base}{head} or --against "
                     f"<branch>{head}; the files to read follow then.")
        return "\n".join(lines)
    if facts.get("groups"):
        lines.append("suggested groups: " + json.dumps(facts["groups"]))
    lines.append(f"hunks of a file: git diff {base} {tip} -- <path>".replace("  ", " "))
    lines += [f"read: {f['path']} +{f['add']} -{f['del']}"
              + (" · changed " + ", ".join(f"{a}-{b}" for a, b in f["changed"]) if f.get("changed") else "")
              for f in files if f["tier"] == "read"]
    return "\n".join(lines)

if __name__ == "__main__":
    sys.exit(main())
