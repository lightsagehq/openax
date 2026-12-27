# Site check: https://neon.com/docs

Checked 2026-12-22 (`ax/site-check.json`): 15 of 1,163 docs pages (found through the sitemap), fetched once as each agent profile.

| Check | Browser | Claude Code | Codex / ChatGPT | Terminal (curl) | Cursor | GitHub Copilot |
|---|---|---|---|---|---|---|
| Pages readable | 15/15 | 15/15 | 15/15 | 15/15 | 15/15 | 15/15 |
| Blocked / empty without JavaScript / errors | 0 | 0 | 0 | 0 | 0 | 0 |
| Markdown copy on request | 0/15 (not requested) | 15/15 | 15/15 | 15/15 | 15/15 | 15/15 |

Same for every agent: `<page>.md` copies exist for all 15 pages; `llms.txt` and `llms-full.txt` exist at `/` and `/docs`; 0 of 25 `llms.txt` links are broken; `robots.txt` allows Claude-User, ChatGPT-User and `*`.

## Problems, worst first

1. **Guessed paths that 404, with no redirect.** Agents often try these; each returns 404:
   - `/docs/quickstart` → closest page `/docs/cli/quickstart`. Ambiguous: the docs also have `/docs/get-started/full-backend-quickstart`, which `/docs/getting-started` already redirects to. Point `/docs/quickstart` at that page.
   - `/docs/installation` → `/docs/cli/install` (a good match).
   - `/docs/sdks` → `/docs/reference/sdk` (a good match).
   - `/docs/authentication` → the tool suggests `/docs/storage/authentication`, which is object storage, not the API or CLI. A better target is `/docs/manage/api-keys` or `/docs/auth/overview`; this is a judgement call for the docs team.
   - `/docs/errors` → the tool suggests `/docs/auth/troubleshooting`, which is not an API-errors page. The API errors live in `/docs/reference/api-rate-limiting` and `/docs/connect/connection-errors`.
2. **No issues found with access.** No bot checks, no login redirects, no JavaScript-only pages. This is a strong base: agents that opened the docs in the runs read them fine (see the report).

Not checked: whether all 1,163 pages behave like the 15 sampled. Fixes: `ax/fixes/`.
