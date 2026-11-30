# review-brief

*Get up to speed with the context, right in the PR itself.*

A skill for AI agents. It writes the description of a merge
request (GitLab) or pull request (GitHub).

A reviewer opens an MR and wants the point in ten seconds. This skill puts the point in pictures:
where the change sits in the plan, the flow before and after, and a table of what behaves
differently. The words only label them.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../docs/screenshots/review-brief-github-dark.png">
  <img alt="A pull request on GitHub whose description is a review-brief" src="../../docs/screenshots/review-brief-github-light.png" width="640">
</picture>

## What you get

A description with these sections. A section with nothing to say is left out.

| Section | What it shows |
|---|---|
| 🎯 **Goal** | What the change achieves, and whether behaviour changes. Two or three lines. |
| 📍 **Where in the plan** | A diagram of the plan: what is done, this MR, what comes next. |
| ⏭️ **Next step** | The next MR, and whether it stacks on this one. |
| 🔀 **Before vs after** | The new flow as a diagram, and a table of each moment before and after. Each difference says why. |
| 🤔 **Why like this** | At most three decisions a reviewer would question, with the reason. |
| 🧪 **How to test** | Scenarios, each with its expected result. |

The diagrams are [Mermaid](https://mermaid.js.org/), which GitHub and GitLab both render.

Before the agent publishes, a small script checks the shape of the description: the sections, a
reason for every difference, and the diagrams. Every count and every "no behaviour change" is
checked in the code first. Caveats and open worries
do not go in the description: the agent tells them to you, and you decide.

## How to use

Ask for it in your own words: "write the MR", "create a PR for this branch", "update the
description of !42". The agent asks before it creates or changes an MR, unless you told it to.

It needs [`gh`](https://cli.github.com/) for GitHub or [`glab`](https://gitlab.com/gitlab-org/cli)
for GitLab, logged in.

## review-brief or storybook?

| | review-brief | [storybook](../storybook/README.md) |
|---|---|---|
| For | A change a reviewer can hold in their head | A big change, or one you must own |
| Lives in | The MR, for the whole team | A local web page |
| Shows | The plan, before and after, how to test | The whole journey through the code, page by page, with the why and the tests |

When a change is too big for a description, the skill says so. It suggests to split the MR, or to
add a storybook.
