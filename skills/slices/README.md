# slices

*Code in steps a reviewer can follow.*

A skill for AI agents. It guides the agent while it writes the code, so the change is easy to
review when it is done.

An agent writes fast, and often in one go: a refactor, the feature, a rename and three small
fixes, all in one diff and one commit. The reviewer must untangle it. This skill makes the agent
plan the change in slices first, and give each slice its own commit.

## What you get

**A slice plan** before the code, in the chat. The agent does not wait for you: it starts. You
read along, and say so when the plan surprises you.

```text
1. refactor  Extract ReminderClock from TaskService. No behaviour change.
2. feature   ReminderClock uses the closed-on date.  👀
3. wiring    TaskController gives the clock to TaskService.
4. tests     A closed task without a closed-on date.

 TaskController
   TaskService
+    ReminderClock.next()
-    computeNextReminder()
```

**One commit per slice.** The subject names one concern. A commit that changes no behaviour says
so, and you can skim it.

**A checkpoint** after each slice marked 👀. The agent stops and asks if you want to review:

```text
👀 Slice 2 of 4: a1b2c3d
ReminderClock now uses the closed-on date. Behaviour changes for closed tasks only.
Look at: ReminderClock.java, ReminderClockTest.java
Next: TaskController gives the clock to TaskService.
Review now, or continue?
```

When the next slice needs a choice the ticket does not settle, the checkpoint adds a short
`Decide:` block with lettered options. When you add work at a checkpoint, the agent shows the new
plan and continues.

**No drive-bys in the diff.** A tiny unrelated fix gets its own `drive-by:` commit at the end.
Anything bigger, the agent does not touch: it tells you under **Noticed**.

**Its own MR** when a slice should be one: a large rename, or a refactor larger than the feature.
The agent asks you. It never creates a branch or an MR by itself.

## Cost

Almost nothing extra. No subagents and no second pass over the diff: only a few lines of plan and
a checkpoint or two. For a small change (one concern, about 3 files or fewer) there is no plan.

## Works with

- **Other implement skills**, such as `/implement` and `/tdd`: slices decides where the commits go.
  The tdd steps stay inside a slice.
- **[review-brief](../review-brief/README.md)**: a slice marked as its own MR becomes the next
  step in the brief.
- **[storybook](../storybook/README.md)**: for a change that stays big, the book tells the whole
  journey.

## How to start it

The agent can start the skill by itself, but another workflow can keep it busy. Add this line to
your `~/.claude/CLAUDE.md`, or to `AGENTS.md` for other agents:

```markdown
Before you write code for a feature, fix or refactor, load the `slices` skill.
```

To clean up the commits of work that is already done, ask: "restructure the commits".
