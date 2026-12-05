---
name: review-brief
description: "Write or update the description of a pull request (GitHub) or merge request (GitLab): visual first, with the plan, the before and after, and how to test. Use whenever you open a PR or MR (gh pr create, glab mr create, a push that creates one), write or revise its body, or the user asks to write the PR or MR."
---

# Review brief

An MR description is **visual first**. A reviewer gets the point from the diagrams and the
tables. The words only label them. Fewer words is better.

This skill is for a change a reviewer can hold in their head. For a bigger change, see
[Too big for a description](#too-big-for-a-description).

## Words

- Write in the language the repo's MRs use. When there are none yet, use the language of the
  session. The section headings follow that language.
- Write short, simple sentences: Simplified Technical English (ASD-STE100), or plain Dutch by the
  same rules. One statement per sentence, 20 words or fewer, active voice.
- Use the repo's own terms. Look in this order, and use the first one you find: `GLOSSARY.md`,
  `CONTEXT.md`, the terms the ADRs define, the names in the code. One word for one thing.

## Template

```markdown
## 🎯 Goal

<2-3 short lines: what this change achieves, and whether behaviour changes>

## 📍 Where in the plan

<mermaid flowchart: done items green, this MR highlighted, the next items, the rest in one node>

<links: the plan · the section for this item>

## ⏭️ Next step

<one line: the next MR or item, and whether it stacks on this one>

## 🔀 Before vs after

<mermaid sequence or flowchart of the new flow>

| Moment | Before | After | Differs? |
|---|---|---|---|
| ... | ✅ ... | ⬜ ... | yes: <why> / no |

## 🤔 Why like this

<at most three bullets: a decision a reviewer would question, and the reason>

## 🧪 How to test

<scenario bullets; the expected result in one line each>

<the attribution line your setup asks for, if any>
```

- Drop a section that has nothing to say: no plan, no 📍; no stacking, no ⏭️; no decision a
  reviewer would question, no 🤔.
- Name the "Before" and "After" columns after what is compared (`Entity` / `DTO`).
- The plan is whatever the work belongs to: an epic, an issue with a task list, a plan file in
  the repo. Find it from the branch name, the commits, or the conversation. Do not invent one.
- A slice plan in the conversation (the `slices` skill) counts too: a slice marked `→ own MR`
  that is not in this MR is the ⏭️ next step, and a node in 📍.

## Rules

- **Every claim is checked in the code.** Before you write a count or "no behaviour change", read
  the call chain. A claim you did not check does not go in the description.
- **No caveats in the description.** Leave out: cost, what is not measured, what is not yet
  tested, differences with an earlier attempt or a source branch, and open worries. The
  description says what the MR does and how to test it. Put caveats in your reply to the user.
- **A "yes" in "Differs?" says why.** That is a behaviour difference with the target branch, not
  a caveat.
- **The title** carries the ticket key and the plan item when there is one:
  `PROJ-123 [step 2] read the profile through the DTO`.
- **Mermaid** renders on GitHub and GitLab. Keep a diagram to the nodes that make the point. Use
  `style` to highlight this MR.

## Too big for a description

The description gets too big when one of these is true:

- The change has two entry points whose paths never meet (a fix in a job and a new screen).
- "Before vs after" needs more than one diagram to make the point.
- A reviewer must follow more than about ten changed files to understand it.

Then the MR is probably two MRs: say so to the user. When it must stay one, keep this description
short, and tell the user that the [storybook](../storybook/README.md) skill
(`/storybook ticket`) gives the reviewer the full journey.

## Publish

Creating or updating an MR is visible to the team. Do it when the user asked for it. Else show
the title and the description, and ask first.

1. Find the host: `git remote get-url origin`. GitHub uses `gh`, GitLab uses `glab`. For a
   self-hosted GitLab, pass `-R <host>/<group>/<project>` or set `GITLAB_HOST`.
2. Write the description to a temporary file. Never pass multi-line text inline.
3. Check it: run `scripts/check.py <file>` from this skill's folder, with the first interpreter
   that works: `python3`, then `python`, then `py -3`. It checks the shape: the sections and
   their order, a reason for each "yes", the length of 🎯 and 🤔, and each diagram's brackets.
   Fix each problem it prints, and run it again until it prints `ok`. It does not check that a
   claim is true: that stays your work.
4. Create or update:

   | | GitHub | GitLab |
   |---|---|---|
   | Create | `gh pr create --base <target> --title "<title>" --body-file <file>` | `glab mr create --target-branch <target> --title "<title>" --description "$(cat <file>)"` |
   | Update | `gh pr edit <nr> --body-file <file>` | `glab mr update <nr> --description "$(cat <file>)"` |

   Push the branch first. On GitLab, `git push -o merge_request.create` also creates the MR, but
   push options take no multi-line text: update the description after.
5. **Read it back**: the host can drop or cut the text without an error.
   - GitHub: `gh pr view <nr> --json body -q .body`
   - GitLab: `glab api projects/<group>%2F<project>/merge_requests/<nr>`, then take `description`.

   Compare it with the file, ignoring trailing whitespace.
6. Give the user the link. Tell them to check in the browser that the mermaid diagrams render.
