# Site check: docs.stripe.com

Checked 2026-12-22 (15 pages sampled from a sitemap of 5,388 docs pages). Source: `ax/site-check.json`.

| Check | Browser | Claude Code | Codex / ChatGPT | Cursor | GitHub Copilot | curl |
|---|---|---|---|---|---|---|
| Pages readable | 15/15 | 15/15 | 15/15 | 15/15 | 15/15 | 15/15 |
| Blocked / empty without JavaScript | 0 | 0 | 0 | 0 | 0 | 0 |
| Markdown served on request | no | 15/15 | 15/15 | no | 15/15 | no |

The same for every agent: `/<page>.md` copies exist for 14 of 15 pages, `llms.txt` exists and all 25 links checked resolve, `llms-full.txt` is missing, and `robots.txt` blocks no agent.

## Problems, worst first

1. **The CLI install page's Markdown copy has no install command.** `https://docs.stripe.com/cli/install.md` (and `cli.md`) say "use the installation script ... or npm" but show no command. The commands (`curl -fsSL https://cli.stripe.com/install.sh | sh`, `npm i -g @stripe/cli@latest`) are only in the page's HTML. Claude Code, Codex and Copilot all get the Markdown copy, so they have to guess or go to GitHub. Checked by fetching the `.md` copy on 2026-12-23.
2. **Guessed paths 404** instead of redirecting: `/getting-started` (page exists at `/get-started`), `/authentication` (at `/api/authentication`), `/api-reference` and `/reference` (at `/api`), `/installation` (at `/cli/install`). The checker found these targets; each should be confirmed before redirecting.
3. **`/llms-full.txt`, `/openapi.json` and `/openapi.yaml` return 404.** The OpenAPI spec lives in the GitHub repo `stripe/openapi`, which the SDK page links, but an agent that guesses a docs path finds nothing.
4. **Several sampled pages have almost no text for agents** (`/terminal/references/sdk-migration-guide`, `sdk-v3/v4/v5-migration-guide`: 42 to 46 words each; they look like tab or index shells). Worth a look; the sample is small and weighted to Terminal pages.

No page was blocked, empty without JavaScript, or behind a login for any profile.
