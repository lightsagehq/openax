# Templates

Replace everything in `<angle brackets>`. Delete a section rather than leave it
empty or guessed.

## AGENTS.md

If `ax/site-check.json` lists an AGENTS.md (`summary.agents_md`), the product
already has one: read it, and draft only what to add or change in it, with the
heading each change goes under, instead of a new file. Use the template below
for a product that has none.

````markdown
# <Product> for coding agents

<One sentence: what the product does, for whom.>

Docs: <docs URL> · API reference: <URL> · Markdown docs index: <llms.txt URL>

## Install

```bash
<exact install command, main SDK>
```

<Other SDKs, one line each: language, package name, install command.>

## Configure

- Set `<ENV_VAR_NAME>` to <what, and where to get it: dashboard path>.
- <Base URL, region or environment variable if the docs require one.>
- Never put the key in client-side code. <Server-only rule, if the docs say so.>

## Authenticate

<The one current way, in 2-5 lines, with a short code block copied from the docs.>

## First call

```<language>
<the smallest working example from the quickstart>
```

## Do

- <Current API version or header, e.g. `<Header>: <version>`.>
- <Idempotency, pagination or retry rule the docs require.>
- <Webhook signature check, if the product sends webhooks.>

## Don't

- <Deprecated package or endpoint> → use <replacement>.
- <Common wrong guess agents make, e.g. a package name that isn't the product's.>

## When something fails

See [errors](<errors.md URL>). The most common:

| Code | Meaning | Fix |
|---|---|---|
| <401> | <...> | <...> |

## More

- [Quickstart](<quickstart.md URL>)
- [Authentication](<authentication.md URL>)
- [Errors](<errors.md URL>)
- <2-5 other pages agents need most, as .md links>
````

## quickstart.md

````markdown
# <Product> quickstart

<What you'll have at the end, in one sentence.>

## 1. Get a key

<Where in the dashboard. The env var name.>

## 2. Install

```bash
<install command>
```

## 3. Make your first call

```<language>
<code>
```

Expected result: <what the response looks like, briefly>.

## Next

- <links to .md pages>
````

## authentication.md

````markdown
# Authenticating with <Product>

## Credentials

<Key types (test/live, secret/publishable, scoped), where to create them, env var names.>

## Sending them

<Header name and format, or SDK constructor, with one code block.>

## Rotating and revoking

<Steps, if documented.>

## Common errors

| Code | Meaning | Fix |
|---|---|---|
````

## errors.md

````markdown
# <Product> errors

<Error body shape, from the spec: the fields and one example.>

| Code | Type | Meaning | What to do |
|---|---|---|---|

## Retries

<Which errors are safe to retry, backoff and rate-limit headers, if documented.>
````

## llms.txt

The format from llmstxt.org: an H1 with the product name, a one-line summary
in a blockquote, optional notes, then H2 sections of links with a short note
each. Link to Markdown pages where they exist.

```markdown
# <Product>

> <One-sentence summary.>

<One or two lines an agent needs before anything else, e.g. the current API version.>

## Docs

- [Quickstart](<URL>.md): install and first call
- [Authentication](<URL>.md): keys and headers
- [Errors](<URL>.md): codes and fixes

## API reference

- [<Area>](<URL>.md): <note>

## Optional

- [<Less important page>](<URL>.md)
```

Keep it to the pages that matter, usually 10 to 60 links. A list of every page
is what a sitemap is for.

## sources.md

```markdown
# Sources

| Fact | File | Source |
|---|---|---|
| Package `@lumen/auth` | AGENTS.md, quickstart.md | https://docs.lumenauth.dev/install |

## Not confirmed

- <Anything marked TODO(confirm), and why.>

## Publish first

- <Links in these files that point to pages not yet published.>
```

## Publishing

| File | Where | Notes |
|---|---|---|
| `AGENTS.md` | `/<docs root>/AGENTS.md`, or where the product already serves one | Link it from the docs home, llms.txt and SDK READMEs. |
| `<page>.md` | next to each HTML page | Also serve it when the request's Accept header asks for `text/markdown`. |
| `llms.txt` | site root, or docs root on a docs domain | Link it from robots.txt or the docs footer if you like; agents also guess the path. |

Most docs platforms (Mintlify, Fern, Docusaurus plugins, GitBook) can serve
`.md` copies and `llms.txt` with a setting; check before building it by hand.
