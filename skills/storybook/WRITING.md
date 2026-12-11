# Writing the words of a book

Read this before you write any text on a page: titles, the line under a title, labels in pictures,
"Why like this?", review points, test lines, and the retelling on the last page.

The reader is a reviewer. They read fast, and they trust text that sounds sure. So every word
must be **plain**, **exact**, and **honest about what is proven**.

## The language of the session

Write the book in the language the session was held in: Dutch (`"lang": "nl"`) or English (the
default). In another language, write in English. In Dutch, the rules below hold as they are: the
same short sentences and the same labels, in Dutch (see the table at the end).

## Plain: Simplified Technical English

Write in **Simplified Technical English** (ASD-STE100). In Dutch, write plain Dutch by the same
rules. The rules that matter most here:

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
as the test writes it, also when it uses a casual word. In a Dutch book, a term stays as the repo
writes it, also when it is English: do not translate `firing date` when the code calls it that.

## Honest: say only what is proven

- A **fact** is something the code or a test shows. Write a fact as a statement, and link its proof.
- A **claim** has no proof. Write it as a statement, and add the label *claim, not proven*.
- A guess gets the label *assumed*.
- A **review point** about a case you did not prove keeps its condition: "**If** a closed task
  has no closed-on date, the code uses the firing date." A review point that asks the reviewer to
  check something never states that thing as a fact.
- A review point about something the code or a record shows is a fact: state it, and show the
  proof. "ADR-0022 says the importer backfills `cancelledOn`. V9 does it." Not "If the ADR says
  …".
- End each review point on the reviewer's decision: "Your decision: keep X, or do Y?"

## Short: the picture carries the page

- The **heart** page draws the mechanism of the change: the one idea a reviewer must understand.
  When the idea is an order in time (clocks, dates, events, retries), draw a timeline. When it is
  a path, draw a flow. A table of the data is the last choice.

- A page has a title and at most two short sentences under it. This is a guideline: a page that
  needs a third sentence may have one.
- Labels in a picture are a few words: "fired 6 March", "closed on 15 April".
- The longer reason goes in the folds: "Why like this?", "Show me the code", "How is it tested".
- Concrete beats general: real dates, real names, real numbers from the tests.

## What a piece of code does

The `does` line of a piece of code says **why these lines are on this page**: what they show
about the page's point. It does not describe the lines. The reviewer can read the lines; they
cannot read why you picked them.

- Good: "Shows that `tijdstipLaatsteWijziging` is left out of the hash."
- Bad: "Takes `beschikbaarVanaf` and `beschikbaarheid`."

Put the pieces in the order of the story: the reader meets them one by one. End with the
line that answers the page title.

When the lines are one example of a pattern, say so: "One of twelve `toByteArray()` functions: the
others follow the same shape." Then put the others in a group that names the pattern.

## The cover and the last page

These two pages are where a reader decides to start, and what they remember.

- The cover shows the problem as a **person or system that uses the code** meets it: what they
  did, and what went wrong or was missing. "You undo an edit on a phone whose clock is behind. The
  edit comes back." The repo's own example is best (an ADR, a test, the ticket), told as that scene.
- The cover title has no names from the code or the records: no method, type, ADR or fixture.
  Those go on the pages. This also holds when the why comes from the records, and the records talk
  like the code.
- The cover's **answer** is the change in one sentence, the conclusion first: "A min/max task now
  counts from the day you close it." With lines, each line also has its own answer, and the cover's
  answer says what they share, or is left out.
- The **retelling** on the last page is at most four sentences, or two per line in a book with
  lines. A reviewer reads it out to a colleague in 30 seconds.
- **Try it yourself** on the last page: one scenario per entry. `do` gives the steps in one line,
  as the user takes them: "Close the task on 15 April." `expect` is a fact the reviewer can see:
  "The task comes back on 15 May." Not "It works", not "The date is correct".
- **Before and after** on the last page: one row per moment, in journey order. `before` and
  `after` say what the user or the next layer sees, as facts. `why` says why the behaviour changed,
  in one sentence, not what the code does.

## The labels in Dutch

| English | Dutch |
|---|---|
| *claim, not proven* | *bewering, niet bewezen* |
| *assumed* | *aangenomen* |
| If ... | Als ... |
| Your decision: keep X, or do Y? | Jouw beslissing: X houden, of Y doen? |

## Done when

Every text on every page passes all of these:

- The cover title is a scene a user knows, without names from the code or the records.
- The heart page has a picture of the mechanism, not only a table.

- Each sentence has one statement and 20 words or fewer.
- Each domain word is the repo's term, and the same term on every page.
- Each statement about behaviour links its proof, or has the label *claim, not proven* or
  *assumed*.
- Each review point keeps its condition when it is not proven, states it as a fact when it is,
  and ends on the reviewer's decision.
- Each piece of code says, in one sentence, why it is on its page, not what its lines contain.
- The cover's answer is one sentence. The retelling has four sentences or fewer.
- Each scenario to try by hand ends on a fact the reviewer can see, not "It works".
- Each behaviour difference that says "yes" has its reason.
