#!/usr/bin/env python3
"""Check a review-brief against the rules in SKILL.md, before it is published.

    check.py <description.md>

Prints `ok`, or one problem per line and exits 1. It checks the shape, not the truth: whether each
claim holds in the code stays the agent's work. Standard library only.
"""
import re
import sys
from pathlib import Path

# The sections, in template order. A heading is known by its emoji, so the words may be in any language.
SECTIONS = ["🎯", "📍", "⏭️", "🔀", "🤔", "🧪"]
REQUIRED = {"🎯": "Goal", "🧪": "How to test"}
MAX_GOAL_LINES = 3
MAX_WHY_BULLETS = 3
YES = re.compile(r"^\s*(yes|ja|oui|sí|si)\b", re.I)
NO = re.compile(r"^\s*(no|nee|non)\b", re.I)
DIAGRAMS = ("flowchart", "graph", "sequenceDiagram", "classDiagram", "stateDiagram", "stateDiagram-v2",
            "erDiagram", "gantt", "journey", "timeline", "gitGraph", "mindmap", "pie", "quadrantChart")
PAIRS = {"[": "]", "(": ")", "{": "}"}


def section_key(heading):
    text = heading.lstrip("#").strip()
    for emoji in SECTIONS:
        if text.startswith(emoji) or text.startswith(emoji.rstrip("️")):
            return emoji
    return None


def split(text):
    """The level-2 sections, as (heading, body lines), outside fenced code."""
    sections, fence, current = [], False, None
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fence = not fence
        if not fence and line.startswith("## "):
            current = (line, [])
            sections.append(current)
        elif current is not None:
            current[1].append(line)
    return sections


def mermaid_blocks(text):
    return re.findall(r"^```mermaid[ \t]*\n(.*?)^```", text, re.S | re.M)


def check_mermaid(block, n):
    problems = []
    lines = [l for l in block.splitlines() if l.strip() and not l.strip().startswith("%%")]
    if not lines:
        return [f"diagram {n}: it is empty"]
    if not lines[0].strip().startswith(DIAGRAMS):
        problems.append(f"diagram {n}: the first line '{lines[0].strip()}' names no diagram type")
    for i, line in enumerate(lines[1:], 2):
        stripped = re.sub(r'"[^"]*"', '""', line)  # brackets inside quoted labels do not count
        stack = []
        for ch in stripped:
            if ch in PAIRS:
                stack.append(PAIRS[ch])
            elif ch in PAIRS.values():
                if not stack or stack.pop() != ch:
                    stack = ["?"]
                    break
        if stack:
            problems.append(f"diagram {n}, line {i}: the brackets do not close: {line.strip()}")
        if stripped.count('"') % 2:
            problems.append(f"diagram {n}, line {i}: a quote does not close: {line.strip()}")
    return problems


def cells(row):
    row = row.strip()
    if not row.startswith("|"):
        return None
    return [c.strip() for c in row.strip("|").split("|")]


def check_table(body):
    """The before/after table: each 'yes' in its last column says why."""
    problems, header = [], None
    for line in body:
        row = cells(line)
        if row is None:
            header = None
            continue
        if header is None:
            header = row
            continue
        if all(re.fullmatch(r":?-+:?", c) for c in row if c):
            continue
        if len(row) != len(header):
            problems.append(f"table row has {len(row)} cells, the header has {len(header)}: {line.strip()}")
            continue
        last = row[-1]
        if YES.match(last):
            reason = last.split(":", 1)[1].strip() if ":" in last else ""
            if not reason:
                problems.append(f"'{last}' says the behaviour differs, but not why: write '{last}: <why>'")
        elif not NO.match(last):
            problems.append(f"the last column says '{last}': start it with yes or no")
    return problems


def check(text):
    problems = []
    sections = split(text)
    keys = []
    for heading, _ in sections:
        key = section_key(heading)
        if key is None:
            problems.append(f"unknown section '{heading.strip()}': the template has 🎯 📍 ⏭️ 🔀 🤔 🧪 only "
                            "(caveats go in your reply to the user)")
        elif key in keys:
            problems.append(f"section {key} appears twice")
        else:
            keys.append(key)
    for key, name in REQUIRED.items():
        if key not in keys:
            problems.append(f"the {key} {name} section is missing")
    if keys != sorted(keys, key=SECTIONS.index):
        problems.append(f"the sections are out of order: {' '.join(keys)}, the template has {' '.join(SECTIONS)}")

    body = {section_key(h): b for h, b in sections}
    goal = [l for l in body.get("🎯", []) if l.strip()]
    if len(goal) > MAX_GOAL_LINES:
        problems.append(f"the 🎯 Goal has {len(goal)} lines: keep it to {MAX_GOAL_LINES}")
    why = [l for l in body.get("🤔", []) if re.match(r"\s*[-*] ", l)]
    if len(why) > MAX_WHY_BULLETS:
        problems.append(f"🤔 has {len(why)} bullets: keep the {MAX_WHY_BULLETS} a reviewer would question")
    if "🔀" in body:
        problems += check_table(body["🔀"])
    if "📍" in body and not mermaid_blocks("\n".join(body["📍"]) + "\n"):
        problems.append("the 📍 section has no mermaid diagram of the plan")
    for n, block in enumerate(mermaid_blocks(text), 1):
        problems += check_mermaid(block, n)
    return problems


def main(argv):
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    # The problems name sections by their emoji; a Windows console writes cp1252 and cannot.
    sys.stdout.reconfigure(encoding="utf-8")
    text = Path(argv[1]).read_text(encoding="utf-8")
    problems = check(text)
    for p in problems:
        print(p)
    if not problems:
        print("ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
