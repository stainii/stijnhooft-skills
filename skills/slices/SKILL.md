---
name: slices
description: "Slices: write code as a plan of reviewable slices, one commit per concern. Use before you write code for a feature, fix or refactor, also inside implement or tdd workflows, or when the user asks to restructure the commits."
---

# Slices

A reviewer reads a change one concern at a time. Build it that way: one **slice** is one concern
and one commit. Other workflows (implement, tdd) still drive the work: where they say "commit at
the end", commit each slice when it is done.

To restructure the commits of finished work, follow [RESTRUCTURE.md](RESTRUCTURE.md) instead.

## Words

Everything you write for the user (plan, checkpoint, last message) follows these rules. Commit
messages follow the language and convention of the repo's commits.

- Write in the language of the session.
- Write short, simple sentences: Simplified Technical English (ASD-STE100), or plain Dutch by the
  same rules. One statement per sentence, 20 words or fewer, active voice.
- Use the repo's own terms. Look in this order, and use the first one you find: `GLOSSARY.md`,
  `CONTEXT.md`, the terms the ADRs define, the names in the code. One word for one thing.

## 1. Plan

A change with one concern, in about 3 files and 100 lines or fewer, is one slice: skip to step 2.

Else, show the slice plan in the chat and start on slice 1 in the same turn:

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

- 3 to 6 slices. Each has one kind and one concern. Kinds: `refactor` (no behaviour change),
  `feature`, `fix`, `wiring`, `tests`, `docs`, `chore`.
- Make the change easy, then make the easy change: refactor slices come first.
- 👀 marks the 1 or 2 slices that settle the design or carry the most risk.
- When the shape of the code changes, add one sketch of at most 10 lines: a diff of the call tree,
  the file tree or the component tree.
- A slice is `→ own MR` when it is a large mechanical change (a rename or a move over many
  files), a refactor larger than the feature it enables, or work for another reviewer. That is a
  decision: ask it now, in the checkpoint format. The user creates branches and MRs.

The plan is done when every slice has one kind and one concern.

## 2. Build each slice

- **One concern.** The tdd red-green steps stay inside the slice.
- **Plan changes.** When the plan turns out wrong, or the user adds work, show the new plan in one
  message and continue.
- **Drive-bys.** You see something outside the slice: a bug, a bad name, dead code. When it is a
  few lines and clearly behaviour-neutral, fix it at the end in its own commit, subject starting
  `drive-by:`. Leave anything larger as it is. Note each one for the last message.
- **Commit.** Run the build steps that generate files (docs, schemas, snapshots), so they join
  the slice. The subject names the one concern. A refactor commit says `No behaviour change.` in
  its body. A generated file that appears after its slice is committed gets its own commit that
  names the slice; earlier slices stay as they are.

A slice is done when it is committed and its tests are green. After a 👀 slice, go to step 3.
After the last slice, go to step 4.

## 3. Checkpoint

Stop and send at most 16 lines:

```text
👀 Slice 2 of 4: a1b2c3d
ReminderClock now uses the closed-on date. Behaviour changes for closed tasks only.
Look at: ReminderClock.java, ReminderClockTest.java
Next: TaskController gives the clock to TaskService.
Decide: where does the clock come from?
  A) A Spring bean. Tests replace it.
  B) A constructor argument. TaskController makes it.
Review now, or continue? And A or B?
```

- What the slice does and whether behaviour changes, in 2 or 3 lines.
- Where to look: the 1 to 3 files that matter, or else a sketch of at most 6 lines.
- What the next slice does, in one line.
- `Decide:` only when a decision is open: one question, lettered options of one line each. Each
  option names its effect.

A decision the ticket does not settle goes in the next checkpoint when one comes before the slice
that needs it. Else stop for it now, in this format. When the user says "no stops" or "stop after
each slice", keep to that for the rest of the work.

## 4. Last message

Say what is done, and list under **Noticed** every drive-by: the ones you fixed, with their
commit, and the ones you left.

The work is done when `git status` is clean, each slice of the plan is one commit, and **Noticed**
holds every drive-by you saw.
