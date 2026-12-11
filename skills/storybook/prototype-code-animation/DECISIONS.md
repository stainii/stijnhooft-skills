# Storybook: story-like code, decisions so far

Checkpoint of a design session on 2026-12-11. This branch holds the prototype; `main` never gets it.

## Run the prototype

```bash
python3 skills/storybook/prototype-code-animation/inject.py .claude/storybooks/<book>.html
```

It writes `<book>.prototype.html` next to the book. The bar at the bottom (or `[` and `]`) switches variants.
Variant `R` is the design we chose. The session used the #93 book (`task-93-tim.html`), which is not in this repo.

## What the book becomes

One reading flow, with no separate presenter mode. Every journey page builds up step by step. To show a book
to a room, you use browser zoom.

### PR 1: code that is easy to read

- Syntax colours from a small lexer in `template.html`, with no new dependency. It covers Java, Kotlin,
  TS/JS, Python and SQL (case-insensitive keywords), plus light colours for JSON, YAML and Markdown. Other
  languages get no colours.
- A word-level diff. It compares a run of removed lines with the added lines after it, so reflowed text
  still lines up. Under 30 % shared words, it marks nothing.
- Long lines wrap.
- More context: the build puts up to 20 extra lines above and below each piece into the book, opened 10 at
  a time. `source.py` already reads the whole file diff.
- Nearby pieces from the same file merge into one piece, with "⋯ N lines" gaps that open the same way.
- `build.py` stops on a code piece without a `does` line.
- `WRITING.md`: pieces in story order, ending with the line that answers the page title.
- No focus ring on the page title: `h1[tabindex="-1"]:focus{outline:none}`. Today's books show a purple
  box after each page change with the keyboard.

### PR 2: Before / Diff / Now

- Each code piece has three buttons. Diff is the default.
- Before and Now fold the other side's lines away.
- Between Before and Now, the code words slide into place (FLIP), with no red or green.
- Nothing plays on its own; every change waits for a click.
- No slide for pieces that only change comments, or that share under 30 % of their words.
- Comment words never slide: only code words are paired.
- Reduced motion turns every animation off.

### PR 3: steps on every journey page

- The step order: the title and pictures, each code piece, Why like this?, How is it tested, Who else uses
  this, then each review point. The folds open as they appear.
- Space shows the next step. When a page has no steps left, Space scrolls again.
- A pill shows "Space next · 3 of 11 · Show all".
- A page keeps what you already showed while the book is open; nothing goes to localStorage.
- The cover and the end page have no steps: they are the overview.

Each PR adds checks to `tests/storybook/test_browser.py`.

## Tried and dropped

| Idea | Why it lost |
|---|---|
| Code along the journey (one running timeline) | "Show me the code" grows too big on late pages |
| A morph that plays as soon as a piece appears | It flickered; the reader wants to click |
| A Replay button | Before and Now are enough |
| The morph settling into the diff view | Replaced by three explicit views |
| "Minor" pieces skipped by the build-up | "Show all" is enough |
| A separate presenter mode: Stage, Flow, Split, Flow with context | The reading flow does the same job |
| A left column with the journey, the steps or the pictures | Not useful enough |
| Steps on the cover and the end page | They are the overview, and should open complete |

## Open for the next session

The user wants to brainstorm the design further, starting from this checkpoint.
