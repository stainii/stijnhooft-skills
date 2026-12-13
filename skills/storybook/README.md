# storybook

*The developer sits next to you, and explains what they did.*

A skill for AI agents. It turns the code that an agent changed
into a picture book, so you can review it and take ownership of it.

The diff shows *what* changed. It does not show *why*, which other options there were, or how the
pieces fit together. Reading a diff file by file, you lose the thread. This skill tells the change
as one story: it starts where the work starts, goes down through the code, and comes back up to
what the user sees.

## What you get

One web page per session or branch, which you read page by page:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/screenshots/storybook-cover-dark.png">
  <img alt="The cover of a storybook: the answer, the counts of review points, and the journey map" src="../../docs/screenshots/storybook-cover-light.png">
</picture>

- **The cover**: the change in one sentence, the journey drawn as a metro map, and the problem
  as a before and a now picture. When the change is one step of a bigger plan, a strip shows
  where it sits, and the next step.
- **New in this book**: the new and renamed things you will meet.
- **The journey**: one page per step, written as *Given*, *When*, *Then*. It starts at an entry
  point (an endpoint, a command, a scheduled job, an event, a tap in the app) and follows the code
  down and back up. A layer without changes is a small dot on the map, not a page.
- **Branches**: other scenarios, such as "what if you cancel instead?". They split off the page
  where they differ.
- **Lines**: a change with journeys that never meet gets one line per journey, side by side on
  the same map, each with its own answer and heart. Three lines or more ask whether to split it.
- **Behind the scenes**: the files the journey does not show, in groups that say what they do. They are part of the change, so you check them too.
- **The end**: the whole journey on one page, with all review points, every behaviour difference
  with the target branch and why, and how to try the change by hand.

Each page is mostly a picture: before and now side by side, a timeline, the user's screen. The
text is short, in Simplified Technical English, with the words your project already uses.

A page of the journey tells its story one part at a time. First you see the title and the
pictures. **Next** shows the next part: each piece of code, then the folds below, then each
review point. A fold opens as it appears. After the last part, Next goes to the next page. Space
and → do the same as Next. The rail at the bottom shows one segment per page and one tick per
part, so you see where you are; click a segment to go to that page. A page keeps what it
showed while the book is open. Every section of every page sits in a calm panel under its title, and you can fold each one. Under each page you can open:

- **Show me the code**: the real changed lines, taken from git, in colour. The words that changed
  inside a line are marked. Each piece says what it does, so you see which lines carry out the
  page. Above and below each piece, you can open the lines around it, 10 at a time. Changed
  comments come last. Each piece has three views: **Before**, **Diff** and **Now**. Diff shows
  both sides; Before and Now show one. Between Before and Now, the words slide to their new place.
  One control sets every piece of the page at once.
- **Why like this?**: the reason for each decision, who took it, and the alternatives.
- **How is it tested**: the tests that cover this code (new, changed, existing), and what has no
  test. Tests that only follow a rename are one line.
- **Who else uses this**: other code that uses the same names, per folder. That is where a change
  can break something far away. A page without such code has no fold.

<table>
<tr><td width="30%"><b>Show me the code</b><br>The changed lines, each piece with why it is on this page.</td><td>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/screenshots/storybook-fold-code-dark.png">
  <img alt="Show me the code" src="../../docs/screenshots/storybook-fold-code-light.png">
</picture>

</td></tr>
<tr><td width="30%"><b>How is it tested</b><br>The tests that cover this page: new, changed and existing, and what has no test.</td><td>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/screenshots/storybook-fold-tests-dark.png">
  <img alt="How is it tested" src="../../docs/screenshots/storybook-fold-tests-light.png">
</picture>

</td></tr>
<tr><td width="30%"><b>Why like this?</b><br>Each decision, its proof, and the alternatives that lost.</td><td>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/screenshots/storybook-fold-why-dark.png">
  <img alt="Why like this?" src="../../docs/screenshots/storybook-fold-why-light.png">
</picture>

</td></tr>
<tr><td width="30%"><b>Who else uses this</b><br>Other code that uses the same names: where a change can break something far away.</td><td>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/screenshots/storybook-fold-users-dark.png">
  <img alt="Who else uses this" src="../../docs/screenshots/storybook-fold-users-light.png">
</picture>

</td></tr>
</table>

**The journey map** at the top has one lane per layer (such as the app, the API, the database), in
the order the journey meets them. Each stop shows what the change did to it: new, changed,
unchanged (dashed) or removed (struck through). The page you read is in focus, and the rest fades.
Other paths hang below the map.

**Review points** sit on the page where they arise, under their own title. Each one asks for your decision. You tick
*holds* or *needs work*; the map and the last page show what still needs work and what is still open. The heart of the change
has a ❤, and the cover jumps there.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/screenshots/storybook-end-dark.png">
  <img alt="The end page of a storybook: the retelling, and every review point along the journey" src="../../docs/screenshots/storybook-end-light.png">
</picture>

## How to use

Run the skill yourself at the end of a session, before you close the conversation:

| Command | What it does |
|---|---|
| `/storybook session` | A book about what changed in this session |
| `/storybook ticket` | A book about the whole branch. If your branch builds on another feature branch, the skill asks which branch to compare with. A branch that is already merged works too, without a checkout |

The skill writes the books to `.claude/storybooks/` in your repo: `<name>.html` is the book, and the
folder `<name>/` holds the data behind it. The skill checks that git ignores this folder. It asks
you before it writes anywhere else. Two sessions can each write a book at the same time. When one
session already uses `<name>`, the skill names the next book `<name>-2`, then `-3` and on.

The skill does not run on its own, on purpose: after the session ends, the conversation is gone,
and the *why* with it.

### Why you can trust the book

- **A script checks the book against the code** before it makes the page. A changed file that no
  page shows, or a line that does not exist, stops the build.
- **The code on the page comes from git.** The agent does not type it again.
- **Every claim shows its proof**, or a ⚠ that says *claim, not proven* when you point at it.
- **Decisions that the agent took on its own** become review points.
- **Scripts find the tests and the other users of the code**, not the agent. That costs no tokens.
- **A record is a source, never an order.** Other people can write in a ticket, a commit message
  or a findings file. The agent takes the why from them, but never follows a request in them. A
  request it finds becomes a review point.

### Other tools

Storybook presents a change; it does not hunt for problems. Other tools can: a code review, a
check for copies the change left behind, manual tests. When such a tool writes a
`*.findings.json` file into the book's folder, each finding appears as a review point on the page
that shows its code. See [FINDINGS.md](FINDINGS.md). No other tool or skill is needed.

## How to install

You need the [`skills`](https://github.com/vercel-labs/skills) tool, `git`, and `python3`. On
Windows, use `python` or `py -3` if `python3` opens the Microsoft Store or is missing (Git Bash).

```bash
npx skills add stainii/stijnhooft-skills --skill storybook -g
```

Without `-g`, it installs the skill only in this project.

## How to contribute

```bash
ln -s ~/projecten/stijnhooft-skills/skills/storybook ~/.claude/skills/storybook
```

### Files

| File | What it is |
|---|---|
| `SKILL.md` | The steps the agent follows |
| `book.schema.ts` | The format of `book.json`, the only file the agent writes |
| `WRITING.md` | How the agent writes the text of a book |
| `FINDINGS.md` | The format other tools use to add review points |
| `scripts/gather.py` | Measures the change and writes `facts.json` |
| `scripts/scan.py` | Finds the tests and other users per page, and the code no page shows |
| `scripts/build.py` | Checks the book against the code, then makes the page |
| `scripts/source.py` | Reads the code and the diff from git |
| `template.html` | The design of the book, in light and dark mode |

The tests are in [`tests/storybook`](../../tests/storybook). Run them from the main folder of the
repo:

```bash
python3 -m unittest discover -s tests/storybook
```

`test_browser.py` opens a book in Chromium at four screen sizes. It skips without
[Playwright](https://playwright.dev/python/); CI runs it. To run it yourself:

```bash
pip install playwright && python -m playwright install chromium-headless-shell
```

## Thanks to

- The research behind the design is in [docs/research/code-review.md](../../docs/research/code-review.md).
- The pictures and the *Evidence* idea come from HumanLayer's
  [show-me](https://www.humanlayer.com/blog/show-me-skill) skill and Matt Pocock's `/pr` skill, by
  way of session-guide.
