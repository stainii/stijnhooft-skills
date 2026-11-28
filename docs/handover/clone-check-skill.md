# Handover: a skill that finds copies a change left behind

For a new session that starts this skill from scratch. Written 2026-11-28, from the session that
designed **storybook** (v2 of [session-guide](../../skills/session-guide/README.md)).

## Why this skill

A change fixes one copy of some code and misses the other. The research calls this the
*completeness* problem: whether a change is complete is one of the things reviewers find hardest to
judge ([docs/research/code-review.md](../research/code-review.md), Tao et al. 2012). An agent makes
this mistake easily, because it edits what it was pointed at.

It is a defect, and it is cheapest to catch **while the agent is still working**: then the agent
fixes the other copy itself. So this is a check for during development and for agent code review,
not a page in the storybook.

## What it does

Given a change (a base commit, or the working tree against `HEAD`):

1. Take the **changed** lines (the new side of each hunk) and, for a deleted or rewritten part, the
   old side too.
2. Look for the same code elsewhere in the repo, in code the change did **not** touch.
3. Report each match: *"you changed this, and here is a copy you did not change"*, with both
   locations, and how alike they are.

The agent (or the reviewer) then judges each hit: a missed spot, or a copy that is meant to differ.
The script finds; it does not judge.

## How (decided: scripted, no new dependency)

Write it in **Python, with only the standard library**, like session-guide's scripts. No Node, no
Java, no server.

Duplicate finders such as Sonar, PMD CPD and jscpd work on **tokens**, as far as we know: drop
whitespace and comments, then look for long runs of the same tokens. That finds:

- **exact copies**, and
- **copies with renamed names**, when names and literals are replaced by placeholders before
  comparing.

It does not find code that does the same thing in another way or another language. That gap is
accepted. Storybook's "who else uses this?" `grep` (same endpoint, type or constant used elsewhere)
covers part of it.

A sketch, to check rather than to follow:

- A simple tokenizer that works across languages: identifiers, numbers, strings, operators;
  comments dropped. A mode that replaces identifiers and literals with placeholders.
- Hash every run of *k* tokens (rolling hash, or winnowing to keep it small), for the changed hunks
  and for every other text source file of the same kind.
- Merge matching runs into regions, and report a region only above a minimum size (Sonar uses
  something like 10 lines or 100 tokens for Java; verify this before copying it).
- Output: JSON for other tools, and a short readable summary. An exit code that a hook or CI can
  use.

Verify the claims about Sonar and CPD against their own docs before relying on them.

## Who uses it

1. **The agent, during development.** After a change, before saying it is done.
2. **Code review.** Your `code-review` skill (`~/.agents/skills/code-review`, installed from Matt
   Pocock's skills) has a **Duplicated Code** smell, but only *within* the change: "the same logic
   shape appears in more than one hunk or file in the change". This check covers the other side: a
   copy *outside* the change. Feed its output to the Standards sub-agent. Careful: that skill is
   installed from elsewhere, so editing it in place is lost on the next update. Decide between a
   fork, a wrapper skill, or a request upstream.
3. **Storybook** reads the JSON when it exists, and turns an open hit into a "missed spot?" review
   point on the page. When the check did not run, the book says nothing.
4. Later, maybe a hook or CI.

## Repo conventions (this repo)

- One skill per folder: `skills/<name>/SKILL.md` (for the agent) and `README.md` (for people).
- Tests in `tests/<name>/`, run with `python3 -m unittest discover -s tests/<name>`. CI runs on
  Linux, macOS and Windows, Python 3.10 and newest, with encoding warnings as errors: open every
  file with `encoding="utf-8"`. Add the new skill to `.github/workflows/`.
- Readable, plain English in the READMEs.

## Open questions for the new session

- The name ("missed-copies", "left-behind", ...).
- Minimum size of a match, and the default for *k*. Too small gives noise (every getter looks like
  every other), too big misses real copies.
- Which files count: only the languages in the change, or all text files? Generated code, vendored
  code and lockfiles must be skipped.
- Speed on a large repo: hash the whole repo each run, or cache?
- How it plugs into `code-review`: fork, wrapper, or upstream.

## An example to test it on

Make a small repo with a function copied into two files, change only one, and expect one hit. Then
the renamed copy, which should match only in placeholder mode. Then a real repo: the `task` repo
(Java and TypeScript), on a few recent commits, to see how noisy it is.
