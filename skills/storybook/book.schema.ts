// book.json: what you write. build.py checks it against the code and renders <book-dir>.html.
//
// Everything a script can find, it finds: changed files, the code behind a Ref, the tests that mention a page's
// symbols, the other code that uses them, changed code no page shows, findings from other tools. Write only what a
// script cannot know: the journey, the pictures, the *why*, and the review points.
//
// Text  plain text, never HTML: `code`, **bold** and *italic* are rendered. Follow WRITING.md.
// Ref   "path:line" or "path:from-to" in the file as it is now. In a changed file, the page shows the diff of
//       those lines; elsewhere, the lines as they are.
// Id    [a-z0-9-]+, unique over lines, pages, branches and review points; not cover, new, behind or end (the book's own pages).
type Text = string; type Ref = string; type Id = string;

interface Book {
  title: string;                 // "#75 · The task that came back"
  meta?: string;                 // "ADR-0022 · d7964ca". Left out: the commit facts.json was gathered at
  lang?: "en" | "nl";            // the language of the session, and of every text in the book; the page's own words follow it. Default "en"
  why: "conversation" | "records"; // records: no transcript, the why comes from ADRs, commits, the ticket
  cover: {
    title: string;               // the problem as the user saw it
    text: Text;                  // one or two sentences
    answer?: Text;               // the change in one sentence, the conclusion first: "A min/max task now counts from the day you close it."
    pictures?: Panel[];          // the user's example, as they saw it: a before and a now panel
  };
  plan?: Plan;                   // the bigger plan this change is one step of. Left out: no plan, no strip on the cover
  news?: { name: string; kind: "new" | "renamed" | "changed"; text: Text; page?: Id }[]; // "New in this book"
  // One journey: heart, journey and branches. Two or more journeys that do not meet: lines instead.
  heart?: Id;                    // the page that holds the core of the change
  journey?: (Page | Grey | Gone)[]; // the main journey in order: Given, When, Then ... back to what the user sees
  branches?: Branch[];
  lines?: Line[];                // the journeys of a change that holds more than one, each a line on the metro map
  groups?: { name: string; match: string[]; text: Text }[]; // "Behind the scenes": files no page shows (globs, ** ok),
                                 // or a Ref for part of a file: "src/Big.kt:77-123"
  retell: Text;                  // the last page: four sentences or fewer; with lines, two per line
  tryIt?: TryIt[];               // the last page: how the reviewer tries the change by hand. Left out: no "Try it yourself"
  differences?: Difference[];    // the last page: each moment of the journey, before and after. Left out: no "Before and after"
}

// One moment of the journey, before and after this change. One row per moment, the same ones and the changed ones.
interface Difference {
  moment: string;                // "You close the task"
  before: Text;                  // what happened at that moment on the target branch: "The next round counts from 6 March."
  after: Text;                   // what happens after this change: "The next round counts from 15 April."
  differs: boolean;              // whether the behaviour changed at this moment
  why?: Text;                    // why it changed. Required when differs is true
  page?: Id;                     // the page where the difference happens: the last page links to it. Required when differs is true
}

// One scenario the reviewer tries by hand, from the cover's before and now: they see the problem go away.
interface TryIt {
  do: Text;                      // the steps, in one line: "Close the task on 15 April, and wait for the next round."
  expect: Text;                  // what the reviewer then sees, as a fact: "The task comes back on 15 May."
  page?: Id;                     // the page where the scenario starts: the last page links to it
}

// Where the change sits in a bigger plan: an epic, an issue with a task list, a plan file. Found, never invented.
interface Plan {
  items: { name: string; state: "done" | "this" | "next" | "later"; link?: string }[]; // in plan order; exactly one
                                 // "this"; the cover folds the "later" items into one node. link: an http(s) address
  next?: Text;                   // the next step, and whether it stacks on this branch: "#19, the end page, on top of this branch."
  stacksOn?: string;             // the branch this change is built on, when it is not the default branch
}

// A journey of its own: it shares no entry point with the others, and does not meet them on the way. A journey that
// only takes another path somewhere is one journey with a branch. Three lines or more: the change is probably more
// than one change, and a review point of kind "split" asks the reviewer whether to split it.
interface Line {
  id: Id;
  name: string;                  // on the map and above each page: two to four words, "Closing a task", "The dialog order"
  answer: Text;                  // this line's change in one sentence, the conclusion first
  heart: Id;                     // a page of this line
  journey: (Page | Grey | Gone)[];
  branches?: Branch[];           // each forks from a page of this line
}

interface Page {
  id: Id;
  g: "Given" | "When" | "Then";
  label: string;                 // on the journey map: two or three words
  layer?: string;                // the lane on the journey map: "Phone", "API", "Scheduler", "Repository". build.py
                                 // guesses it from the path, by the repo's own folder name where it can (scan.py prints
                                 // the guess): set it when the guess is wrong.
                                 // Use the same few names on every stop; the map has one lane per name.
  bn?: Text;                     // one line of before → now, on the last page
  kick?: string;                 // the line above the title: "Then · one hour later, the due check asks"
  title: string;
  sub?: Text;                    // at most two short sentences
  pictures?: Panel[];            // side by side; before and now for a bug fix or a changed feature
  contract?: { label: Text; before?: string[]; after: string[] }; // what this layer hands to the next
  code: Code[];                  // "Show me the code": every changed line this page is about, in story order. Changed comments show last.
  symbols?: string[];            // names in this page's code (methods, types, fields): finds tests and other users
  why?: Why[];
  tests?: { at: Ref; proves: Text }[]; // the tests that matter, with what each proves (others are listed by name)
  untested?: { what: string; text: Text; pin?: Id }[]; // what no test covers
  checks?: Check[];              // review points, on the page where they arise
}

// A piece of code with what it does, in one sentence: why these lines are on this page, not what they contain.
// "Shows that the round counts from the closure date, not the firing date." Not "Takes closedOn and firedOn".
interface Code { at: Ref; does: Text }

interface Grey { grey: string; at: Ref; layer?: string } // a layer the journey passes, unchanged: on the map, no page
interface Gone { gone: string; was: string; layer?: string } // a stop the journey no longer passes: a removed or moved
                                 // file, or code removed from a file (was: its path). On the map, struck through.

interface Branch {
  id: Id;
  from: Id;                      // the page where the journey forks
  label: string;                 // "Cancel instead"
  bn?: Text;
  pages: Page[];                 // one to three; "next" after the last returns to the journey
  gone?: Gone[];                 // stops this path no longer passes: a removed file that belonged to this scenario, not
                                 // to the main journey. Its first page and the end page show them struck through.
}

interface Panel {
  label?: string;                // "Before", "Now", "Phone → back-end"
  tone?: "before" | "now";
  big?: Text;                    // a large line: "fired 6 March"
  note?: Text;                   // a small line under it
  timeline?: Timeline;
  flow?: string[];               // boxes with arrows between them
  rows?: [left: string, right: string, tone?: Tone][]; // a list, like the user's screen
  table?: { head: string[]; rows: string[][] };
  code?: string;                 // a few characters of code or JSON, shown as is
}

interface Timeline {             // dates YYYY-MM-DD
  from: string; to: string;
  marks?: { at: string; text: string; tone?: Tone }[];
  spans?: { from: string; to: string; text: string; tone?: Tone }[];
  arrows?: { from: string; to: string; text: string; tone?: Tone }[];
}
type Tone = "good" | "bad" | "n";

interface Why {
  title: string;                 // "One record with two dates, not two methods."
  text: Text;
  from: string;                  // where the reason comes from: "you", "the agent", "ADR-0022", "the commit message"
  proof?: Ref | string;          // a Ref, or a test or fixture by name
  claim?: true;                  // no proof: the page shows "claim, not proven"
  alternatives?: Text[];         // each rejected alternative and why it lost
}

interface Check {
  id: Id;
  sev: "high" | "med" | "low" | "ok"; // ok: checked, holds
  kind: string;                  // "assumption", "behaviour change", "agent default", "one-way door", ...
  title: string;                 // a question or a claim to check
  text?: Text;
  says?: { label: string; text: Text }; does?: { label: string; text: Text }; // side by side
  steps?: { text: Text; bad?: true }[]; // a scenario; mark the step where it goes wrong
  code?: Ref;
  command?: string;              // a query or command that settles it
  ask?: Text;                    // "Your decision: ...?" Required, except when sev is ok.
}
