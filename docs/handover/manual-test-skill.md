# Handover: a skill that runs manual tests

For a new session that starts this skill from scratch. Written 2026-11-28, from the session that
designed **storybook** (v2 of [session-guide](../../skills/session-guide/README.md)).

## Why this skill

Storybook presents a merge request to its reviewer as a picture book: one user journey, written as
Given / When / Then, followed through the code from top to bottom and back. Along the way it
asks questions that try to break the change ("you tap *Fed* at 23:50, then again at 00:10 on the
watch: when is the next reminder?").

A question like that is only a thought experiment. The reviewer has to run it in their head, and
the research says that is where they fail: fluent AI output makes people *more* sure that it is
right ([docs/research/code-review.md](../research/code-review.md), Perry et al. 2023). This skill
turns those questions into proof: it runs the scenario on the real app and reports what happened.

## The split between the two skills

- **Storybook** knows the journey and the weak spots. It *writes* the scenarios.
- **This skill** *runs* them, and writes back what it saw.
- Storybook then shows the result on the page the scenario belongs to: as proof, or as a failed
  check the reviewer must decide on.

The skill must also work on its own: a developer asks "test that cancelling a chore works on my
phone", with no book involved.

## The handover format (a proposal, decide it in the new session)

Storybook writes one file per book, for example `.claude/session-guides/<name>/scenarios.json`:

```json
[
  {
    "id": "old-client-cancel",
    "page": "cancel",
    "pin": "oldclient",
    "title": "A phone on the old app cancels a chore",
    "why": "An old client sends no cancelledOn. Does the chore come back overdue?",
    "given": ["A 5-day chore that appeared 40 days ago and is still open"],
    "when": ["Cancel it with a patch that carries only { status: CANCELLED }"],
    "expect": ["No new task for this chore before 5 days from today"],
    "how": "api"
  }
]
```

This skill writes the results next to it, in `scenario-results.json`:

```json
[
  {
    "id": "old-client-cancel",
    "status": "failed",
    "observed": "A new task appeared within the hour, dated 40 days ago",
    "evidence": ["screenshots/old-client-cancel-1.png", "logs/old-client-cancel.txt"],
    "commit": "d7964ca",
    "ranAt": "2026-11-28T10:12:00+01:00"
  }
]
```

`status` is `passed`, `failed`, or `blocked` (could not run, with the reason in `observed`).

## What the environment offers

The user works in the Claude desktop app. These tools exist in that app and are worth designing
around:

- **The built-in browser** (`mcp__Claude_Browser__*`): opens pages, clicks, types, reads the page,
  takes screenshots, reads the console and network requests.
- **Dev servers** through `.claude/launch.json` and `preview_start`.
- **The iOS simulator** (`mcp__Claude_Code_iOS_Simulator__control`): launch an app, tap, swipe,
  type, screenshot.
- Plain `curl` or a test client for scenarios on the API (`"how": "api"`).

A scenario that needs time to pass (an hourly check, five days of quiet) cannot wait in real time.
Find out how the project under test lets a test move its clock. The `task` repo, for example, has a
`Clock` bean and tests that move it.

## Repo conventions (this repo)

- One skill per folder: `skills/<name>/SKILL.md` (for the agent) and `README.md` (for people).
- Tests in `tests/<name>/`, run with `python3 -m unittest discover -s tests/<name>`. CI runs them on
  Linux and Windows, so read and write files as UTF-8.
- Scripts do the mechanical work; the agent writes only what a script cannot know. That keeps a
  run cheap.
- Readable, plain English in the READMEs.

## Open questions for the new session

- The name of the skill.
- Is the format above right? Who owns it: storybook, this skill, or a small shared spec?
- How does a scenario set up its *Given* (seed data, a fixture, the app's own UI)?
- How does it move time?
- What counts as evidence, and where is it stored?
- Which actions does the skill refuse, or ask first about? It drives a real app, maybe with real
  data.
- What does it do when the app is not running, or the page needs a sign-in?

## An example to test the design on

The `task` repo, commit `d7964ca` (#75: a min/max round counts from the day you closed it). Its
storybook prototype is `.claude/session-guides/storybook-d7964ca-min-max.html` in that repo. Two
scenarios from it:

1. **Done late.** A 5-day chore appeared 40 days ago. Tick it off today. Expect: no new task until
   5 days from today. (The bug was a new, overdue task within the hour.)
2. **Old client cancels.** As in the example above. Nobody has run this yet, so the outcome is
   unknown.
