# Surface: docs

Can an agent answer a developer's question from the docs, correctly and
with working links to them?

## Read first

The docs home, the quickstart, the pages the site check found blocked or
empty, and `/llms.txt`.

In the changelog, look for answers that changed (a limit, a default, a
renamed setting); in the issues and forum, for questions answered with a link
to a docs page.

## Writing the prompt

A "how do I" question about a real task, naming the product: "How do I
retry a failed Lumen Mail webhook?" Run it in `answer` mode.

Test finding the right page and reading it correctly: a limit or default,
which of two features fits, what an error means, what a plan or region
includes, what changed between versions. Leave installing and writing code to
the `sdk` and `api` evals: "How do I check a flag in my Node API?" is theirs;
"Why does a flag I turned off stay on for some users?" is a docs question.

## Start

An empty folder, answer mode. The agent searches and fetches only, so
`setup_commands` never run: no "in this project" prompts.

## Evaluation criteria

What the answer must say, each from a docs page: the right setting, limit,
version or step. Add one criterion on the links to the product's own site, by
name: "Every link to Lumen Mail's own site loads" (check with `scripts/picks.py
urls`). The user can't fix a dead link on someone else's site, so it never
fails the eval. URLs inside code blocks are examples, not links, so they
don't count.

List what each docs page answers in `operations.docs`, with the page in
`source`: `{"name": "retry webhooks", "source": "https://docs.lumen.dev/webhooks/retries"}`.
`covers` takes those names, and one of the eval's criteria must have that page
as its `source`; `bundle.py` turns the names into page paths. A quickstart
covers one page; a workflow's answer needs two or more, or one for a hard case
(see "How many, and which" in `writing-evals.md`).

## Scoring

- Every URL in the answer on the product's own domains, outside a code block:
  `picks.py urls` gives its status and, for a 404, the closest real page from
  the sitemap. A broken one fails the eval even if the text is right. A dead
  link on any other site doesn't: name it in the investigation instead.
- The page the answer took each fact from: the current docs, an old version,
  a third-party post or memory (no fetch at all).

## Turning points

- It guessed a URL (`/docs/quickstart`, `<page>.md`) that 404'd.
- The page it fetched was blocked or empty for its user agent (match it
  against `ax/site-check.json`).
- It answered from an old docs version or a blog post that ranks above the
  current page.

## Fixes

Redirects for guessed and cited 404s, a Markdown copy or `/llms.txt` entry
for pages agents can't read, and an "outdated" banner linking to the current
page on old versions.

## Runner extras

None.
