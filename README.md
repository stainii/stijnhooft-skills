# stijnhooft-skills

Skills for AI agents. A skill teaches the agent a new task.

## Skills

| | Skill | What you get |
|---|---|---|
| 🧱 | [**slices**](skills/slices/README.md) | *Code in steps a reviewer can follow.*<br>A slice plan before the code, one commit per concern, and a checkpoint where you can review. |
| 📮 | [**review-brief**](skills/review-brief/README.md) | *Get up to speed with the context, right in the PR itself.*<br>A visual description for your MR or PR: the plan, the flow before and after, how to test. |
| 📖 | [**storybook**](skills/storybook/README.md) | *The developer sits next to you, and explains what they did.*<br>A picture book of the change: one journey through the code, page by page, with the why and the tests. |

## What to use when

An agent writes code fast. Somebody still has to understand it before it merges. The slices skill
makes the change easy to follow while the agent writes it. The other two skills tell the reviewer
what changed and why: pictures first, in the project's own words.

```mermaid
flowchart LR
    start([🤖 The agent writes code]) --> slices[🧱 slices<br/>one commit per concern]
    slices -- own MR --> start
    slices --> done([🤖 The agent is done])
    done --> q{Can a reviewer<br/>hold it in their head?}
    q -- yes --> brief[📮 review-brief]
    q -- no --> split{Can you split it?}
    split -- yes --> more[Two smaller MRs] --> brief
    split -- no --> both[📮 review-brief<br/>+ 📖 storybook]
    brief --> team[(MR or PR<br/>👥 the team)]
    both --> team
    both --> owner[(Local web page<br/>🧑‍💻 the owner)]

    style slices fill:#fef3c7,stroke:#d97706
    style brief fill:#d1fae5,stroke:#059669
    style both fill:#dbeafe,stroke:#2563eb
```

The review-brief says when a change is too big for it.

| | 📮 review-brief | 📖 storybook |
|---|---|---|
| **For** | A change you can hold in your head | A big change, or code you must own |
| **Read in** | ⏱️ One screen | ⏱️ About the time the diff takes |
| **Lives in** | 👥 The MR or PR, for the team | 🧑‍💻 A local web page that git ignores |
| **Shows** | 📍 plan · 🔀 before and after · 🧪 how to test | 🗺️ journey · 🤔 why · 🧪 tests · ✅ review points |
| **Start** | 💬 "Write the PR" | ⌨️ `/storybook session` or `/storybook ticket` |

<details>
<summary><b>📮 What a review-brief looks like</b></summary>

The description of [stainii/task#93](https://github.com/stainii/task/pull/93), on GitHub. The
storybook below is about the same change.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/review-brief-github-dark.png">
  <img alt="A pull request on GitHub whose description is a review-brief: goal, plan diagram, before and after diagram and table, why, and how to test" src="docs/screenshots/review-brief-github-light.png" width="640">
</picture>

</details>

<details>
<summary><b>📖 What a storybook looks like</b></summary>

The cover: the problem as the user met it, the answer in one sentence, and the journey as a metro
map with one lane per layer.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/storybook-cover-dark.png">
  <img alt="The cover of a storybook: the answer, the counts of review points, and the journey map" src="docs/screenshots/storybook-cover-light.png">
</picture>

The heart: the page that holds the mechanism, here before and now on a timeline.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/storybook-heart-dark.png">
  <img alt="The heart page of a storybook: the journey map, and a before and now timeline" src="docs/screenshots/storybook-heart-light.png">
</picture>

Under each page, folds you open when you need them:

<table>
<tr><td width="30%"><b>Show me the code</b><br>The changed lines, each piece with why it is on this page.</td><td>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/storybook-fold-code-dark.png">
  <img alt="Show me the code" src="docs/screenshots/storybook-fold-code-light.png">
</picture>

</td></tr>
<tr><td width="30%"><b>How is it tested</b><br>The tests that cover this page: new, changed and existing, and what has no test.</td><td>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/storybook-fold-tests-dark.png">
  <img alt="How is it tested" src="docs/screenshots/storybook-fold-tests-light.png">
</picture>

</td></tr>
<tr><td width="30%"><b>Why like this?</b><br>Each decision, its proof, and the alternatives that lost.</td><td>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/storybook-fold-why-dark.png">
  <img alt="Why like this?" src="docs/screenshots/storybook-fold-why-light.png">
</picture>

</td></tr>
<tr><td width="30%"><b>Who else uses this</b><br>Other code that uses the same names: where a change can break something far away.</td><td>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/storybook-fold-users-dark.png">
  <img alt="Who else uses this" src="docs/screenshots/storybook-fold-users-light.png">
</picture>

</td></tr>
</table>

</details>

## How to use

Each skill has its own README with all the details.

For **review-brief**, ask in your own words: "write the MR", "create a PR for this branch". The agent asks
before it creates or changes one.

For **slices**, the agent starts it before it writes code. Another workflow can keep it busy, so
add this line to `~/.claude/CLAUDE.md`, or to `AGENTS.md` for other agents:

```markdown
Before you write code for a feature, fix or refactor, load the `slices` skill.
```

For **storybook**, run it at the end of a session, before you close the conversation:

| Command | What it does |
|---|---|
| `/storybook session` | A book about what changed in this session |
| `/storybook ticket` | A book about the whole branch |

## How to install

You need the [`skills`](https://github.com/vercel-labs/skills) tool. This command installs the
skill for all your projects:

```bash
npx skills add stainii/stijnhooft-skills --skill storybook -g
```

Replace `storybook` with `review-brief` or `slices` for the other skills.

Without `-g`, it installs the skill only for the project you are in.

To get the newest version:

```bash
npx skills update
```

## How to contribute

Get the code, and link the skill into Claude Code. Then Claude Code uses your changes right away.

```bash
git clone https://github.com/stainii/stijnhooft-skills.git ~/projecten/stijnhooft-skills
```

```bash
ln -s ~/projecten/stijnhooft-skills/skills/storybook ~/.claude/skills/storybook
```

Each skill has its own folder, `skills/<name>/`, with two files:

- `SKILL.md`: the instructions for the agent.
- `README.md`: the explanation for people.

Tests go in `tests/<name>/`. They are not in the skill folder, so they are not installed. Run them
from the main folder of the repo:

```bash
python3 -m unittest discover -s tests/storybook
python3 -m unittest discover -s tests/review-brief
python3 -m unittest discover -s tests/repo
```

`tests/repo` checks the repo itself: each skill's name and description, and that every link and
picture in the docs exists. Its Mermaid test needs Playwright, and skips without it.

To add a skill, make a new folder in `skills/` and add a row to the table above.
