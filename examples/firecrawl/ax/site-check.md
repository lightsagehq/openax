# Site check: docs.firecrawl.dev

Fetched 15 of 1,478 sitemap pages once per agent profile (`ax/site-check.json`).

| Check | Browser | Claude Code | Codex/ChatGPT | Terminal (curl) | Cursor | Copilot |
|---|---|---|---|---|---|---|
| Pages readable | 15/15 | 15/15 | 15/15 | 15/15 | 15/15 | 15/15 |
| Blocked / empty without JavaScript | 0 | 0 | 0 | 0 | 0 | 0 |
| Markdown served on request (`Accept: text/markdown`) | no | 15/15 | 15/15 | no | no | 15/15 |
| `<page>.md` copies | 15/15 (same for every agent) | | | | | |
| llms.txt / llms-full.txt | yes / yes (same for every agent; 0 of 25 checked links broken) | | | | | |

No agent was blocked and nothing needed JavaScript. The docs are in good shape for reading. Problems, worst first:

1. **Guessed paths that 404.** `/getting-started`, `/installation`, `/reference`, `/openapi.json` and `/openapi.yaml` all return 404. The real OpenAPI file is `/api-reference/v2-openapi.json`, which only llms.txt links. (`/errors` already redirects to `/api-reference/errors`.) Draft: `ax/fixes/redirects.md`.
2. **Package names differ between pages.** The Node SDK page installs `firecrawl`; the v1-to-v2 migration prompt says `@mendable/firecrawl-js`; the Python page says `pip install firecrawl` while the migration prompt says `firecrawl-py`. Both names resolve to the same version (npm 4.61.0, PyPI 4.63.0), so nothing breaks, but agents see two answers. Draft: `ax/fixes/AGENTS.md`.
3. **The older API overview still ranks.** `/api-reference/introduction` says it is superseded by `/api-reference/v2-introduction` but is still the page evals and agents land on for auth.
