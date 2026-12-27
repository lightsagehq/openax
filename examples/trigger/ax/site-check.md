# Site check: https://trigger.dev/docs

Checked 2026-12-23. 15 of 457 docs pages (from the sitemap), fetched once per agent profile. Raw results: `ax/site-check.json`.

| Check | Browser | Claude Code | Codex/ChatGPT | curl | Cursor | Copilot |
|---|---|---|---|---|---|---|
| Pages readable | 15/15 | 15/15 | 15/15 | 15/15 | 15/15 | 15/15 |
| Blocked or empty without JavaScript | 0 | 0 | 0 | 0 | 0 | 0 |
| Markdown on request (`Accept: text/markdown`) | no | 15/15 | 15/15 | no | no | 15/15 |

Same for every agent: `<page>.md` copies exist for 15 of 15 pages; `llms.txt` and `llms-full.txt` exist at both `/` and `/docs/`; 0 of 25 `llms.txt` links checked are broken; `robots.txt` exists and allows `Claude-User`, `ChatGPT-User` and `*`.

## Problems, worst first

1. **Guessed paths that 404** (agents try these): `/docs/quickstart`, `/docs/getting-started`, `/docs/installation`, `/docs/authentication`, `/docs/errors`, `/docs/api-reference`, `/docs/reference`, `/docs/sdks`, `/openapi.json`, `/openapi.yaml`. The check's nearest-page suggestion for `/docs/api-reference` and `/docs/reference` is the AI agents SDK reference, which is the wrong page for the REST API, so those two need a different target (the Management API overview). The OpenAPI spec is live at `/docs/v3-openapi.yaml` (HTTP 200). Draft: `ax/fixes/redirects.md`.
2. **CLI introduction table is incomplete.** Found while reading the CLI pages, not by the script: https://trigger.dev/docs/cli-introduction lists 8 commands and leaves out `tasks`, `runs`, `env`, `promote` and `projects`, which have their own pages. Draft: `ax/fixes/cli-introduction-commands.md`.
3. `/vs/hatchet` returns 404 while `/vs/inngest`, `/vs/temporal` and `/vs/bullmq` exist (checked with curl).

No page was blocked, no login redirect, and no page was empty without JavaScript.
