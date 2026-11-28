# Writing the words of a book

Read this before you write any text on a page: titles, the line under a title, labels in pictures,
"Why like this?", review points, test lines, and the retelling on the last page.

The reader is a reviewer. They read fast, and they trust text that sounds sure. So every word
must be **plain**, **exact**, and **honest about what is proven**.

## Plain: Simplified Technical English

Write in **Simplified Technical English** (ASD-STE100). The rules that matter most here:

- One statement per sentence. A sentence has 20 words or fewer.
- Active voice: the code, the reviewer, or the user does the action.
- Write words in full: "it is", "does not", "cannot".
- One word for one thing. When you call it the *firing date* once, call it the *firing date* on
  every page.
- Use simple tenses: "fires", "fired", "will fire".

## Exact: the repo's own words

Use the repo's **ubiquitous language**. Find it in this order, and use the first one you find:

1. `GLOSSARY.md`. When the repo has more than one, `GLOSSARY-MAP.md` names the right one.
2. `CONTEXT.md`, or another file that says it holds the domain terms.
3. The terms the ADRs define.
4. The names in the code: types, methods, columns.

Use these terms on every page, also in pictures and on the journey map. Write a test's name exactly
as the test writes it, also when it uses a casual word.

## Honest: say only what is proven

- A **fact** is something the code or a test shows. Write a fact as a statement, and link its proof.
- A **claim** has no proof. Write it as a statement, and add the label *claim, not proven*.
- A guess gets the label *assumed*.
- A **review point** is a question. It keeps its condition: "**If** a closed task has no
  closed-on date, the code uses the firing date." A review point that asks the reviewer to check
  something never states that thing as a fact.
- End each review point on the reviewer's decision: "Your decision: keep X, or do Y?"

## Short: the picture carries the page

- A page has a title and at most two short sentences under it. This is a guideline: a page that
  needs a third sentence may have one.
- Labels in a picture are a few words: "fired 6 March", "closed on 15 April".
- The longer reason goes in the folds: "Why like this?", "Show me the code", "How is it tested".
- Concrete beats general: real dates, real names, real numbers from the tests.

## The cover and the last page

These two pages are where a reader decides to start, and what they remember.

- The cover shows the problem as the user saw it, with a real example. The repo's own example is
  best (an ADR, a test, the ticket).
- The **retelling** on the last page is at most four sentences. A reviewer reads it out to a
  colleague in 30 seconds.

## Done when

Every text on every page passes all of these:

- Each sentence has one statement and 20 words or fewer.
- Each domain word is the repo's term, and the same term on every page.
- Each statement about behaviour links its proof, or has the label *claim, not proven* or
  *assumed*.
- Each review point keeps its condition and ends on the reviewer's decision.
- The retelling has four sentences or fewer.
