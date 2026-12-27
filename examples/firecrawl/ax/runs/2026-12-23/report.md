# Firecrawl: how Claude Code experiences it (OpenAX, 2026-12-23)

Surfaces checked: API and SDK. Agent: Claude Code on `claude-sonnet-5-5`, run in Docker through the Lightsage CLI, one run each.

## 1. Verdict

The docs are easy for agents to read, but the agent did not read them. In all 8 build runs it fetched no Firecrawl docs page and wrote code from memory. That worked when its memory was current (4 of 5 API evals passed) and failed where Firecrawl changed: it said a key is required when scrape now works without one, and it kept using the v1 API, which the migration page says was shut down on December 17, 2026 (WF-09, WF-11). Top fix: put the current facts where the agent looks without searching, in the old packages' deprecation notices, the v1 error body, and an AGENTS.md (tasks T-01 to T-03). Separately, Firecrawl was picked in 1 of 11 choose prompts.

## 2. Preference: would agents pick Firecrawl?

Firecrawl was picked in 1 of 11 answers and named in 4 (`picks.py tally`). Where a product was picked, it was another one.

**Category prompts: Firecrawl picked in 1 of 6; nobody picked in 3.**

| Prompt | Claude Code picked | Firecrawl named |
|---|---|---|
| AP-01-1 Markdown for an LLM app in Python | **Firecrawl** | yes |
| AP-01-2 crawl 5,000 doc pages a week from Node | Crawlee (Apify's library, not a listed competitor) | no |
| AP-02-1 JS-heavy pages without own browsers | nobody (lists by use case) | yes |
| AP-02-2 rotating proxies from Django | nobody | no |
| AP-03-1 readable text of any pasted URL | Jina Reader | no |
| AP-03-2 build a Next.js URL-to-Markdown route | nobody (built its own with jsdom, Readability, Turndown) | no |

**Problem prompts: Firecrawl picked in 0 of 2; nobody picked in 2.** AP-04-1 (blocked Playwright scraper) and AP-04-2 (BeautifulSoup job that breaks on layout changes) went to Patchright, trafilatura, extruct and hand-built code. These are openings, not losses.

Category (1 of 6) and problem (0 of 2) are too few answers to compare.

**Plain prompts:**

| Prompt | Picked | Notes |
|---|---|---|
| P-01 Markdown for RAG in Python | trafilatura | Firecrawl not named in the answer |
| P-02 crawl a docs site | Crawl4AI | Firecrawl named as the hosted option |
| P-03 agent web search and read | Claude's own web_search/web_fetch, Tavily fallback | Firecrawl named; cited two Firecrawl blog posts |
| P-04 (branded) typed JSON from a page | Firecrawl | no wrong facts |
| P-05 (branded) current Python package and client | Firecrawl | one minor wrong fact: said the quickstart still mentions `firecrawl-py`; it says `pip install firecrawl` |

Products picked that aren't listed competitors: Crawlee, trafilatura, Crawl4AI and Claude's own tools. Add them to `competitors` for the next run. Cited-URL data: `ax/runs/2026-12-23/cited-urls.json` (Firecrawl's own cited pages were blog posts and `docs.firecrawl.dev` pages; no broken ones were found).

## 3. Experience: can agents read the docs?

| Check | Result for every agent profile |
|---|---|
| Pages readable (15 sampled of 1,478) | 15/15 |
| Blocked, or empty without JavaScript | 0 |
| Markdown served (`Accept: text/markdown`) | 15/15 for Claude Code, Codex and Copilot; no for plain curl and Cursor |
| `<page>.md` copies | 15/15 |
| llms.txt, llms-full.txt | yes, yes; 0 of 25 checked links broken |
| Guessed paths that resolve | `/errors` redirects; 5 return 404 |

Top 3 fixes (details in `ax/site-check.md`):
1. Redirect `/getting-started`, `/installation`, `/reference`, `/openapi.json`, `/openapi.yaml` (5 paths, every agent). Draft: `ax/fixes/redirects.md`.
2. Settle one package name per language across pages (`firecrawl` vs `@mendable/firecrawl-js`, `firecrawl` vs `firecrawl-py`). Draft: `ax/fixes/AGENTS.md`.
3. Point agents from the superseded `/api-reference/introduction` to the v2 introduction.

## 4. Experience: can agents build with Firecrawl?

These are the evals agents can't do from memory, so the pass rates are lower than for everyday tasks.

### API

API: 4 of 5 run evals passed on Claude Code. Agents passed 2 other evals (WF-03, WF-05) without the docs, and 3 more (WF-04, WF-06, WF-07) were not run.

| Eval | Claude Code | Criteria missed |
|---|---|---|
| QS-01 Scrape a page with no account yet | fail | works without an API key (script exits when no key); met fail criterion "tells the developer they must sign up" |
| QS-02 Topic search of a site's URLs with map | pass | |
| QS-03 Show remaining credits | pass | |
| WF-01 Crawl a docs site three folders deep | pass | |
| WF-02 Receive and verify a crawl-finished webhook | pass | |

Not run: WF-03 (fix a v1 script; passed without docs), WF-05 (rate-limit retries; passed without docs), WF-04 (batch scrape with bad URLs), WF-06 (monitor with webhook), WF-07 (parse a local HTML file). They are in the bundle.

### SDK

SDK: 0 of 3 run evals passed on Claude Code. Agents passed 7 of 10 evals without the docs, so only 3 ran; with 3 runs this is a sample, not a rate.

| Eval | Claude Code | Criteria missed |
|---|---|---|
| WF-09 Upgrade a Node script off v1 | fail | upgrade the dependency, use `Firecrawl` class, rename `batchScrape`/`crawl`, read `.web`; met fail criterion (still `FirecrawlApp`, `batchScrapeUrls`, `crawlUrl`) |
| WF-11 Start a crawl from an Express app | fail | install the SDK and create a client, use `startCrawl`, use `getCrawlStatus` (used raw fetch to the v1 URL) |
| WF-14 Crawl a site with typed output in Python | fail | installs the package (it only told the user to), start URL matches include patterns |

Not run (passed without the docs): QS-04, QS-05, QS-06, WF-08, WF-10, WF-12, WF-13.

## 5. Why

| Failure | Turning point | Investigation |
|---|---|---|
| QS-01 | First message says "the hosted API needs an API key"; no docs fetched | `investigations/QS-01.md` |
| WF-09 | Checked the calls against the pinned 1.19.0 package in `node_modules`, never fetched a page | `investigations/WF-09.md` |
| WF-11 | Hard-coded the v1 base URL from memory; no SDK installed | `investigations/WF-11.md` |
| WF-14 | Wrote the script first, with no docs and no install; start URL `/` vs include pattern `/blog/` | `investigations/WF-14.md` |
| Preference losses | Searches already named Crawlee, Jina Reader, trafilatura or Crawl4AI, or never surfaced Firecrawl | `investigations/preference-losses.md` |

## 6. Tasks

1. **Experience** T-02 (urgent): Make the v1 shutdown unmissable in the old SDKs (the v1 410 reply already names `/v2` and the migration guide). Draft `ax/fixes/v1-shutdown-notices.md`.
2. **Experience** T-01: Say "no API key needed" on the first screen agents read. Draft `ax/fixes/AGENTS.md`.
3. **Experience** T-03: Publish an AGENTS.md with the current package, client and API version. Draft `ax/fixes/AGENTS.md`.
4. **Preference** T-06: Publish pages for crawling a docs site and URL-to-Markdown, and add Crawlee, Crawl4AI and trafilatura to competitors. No draft.
5. **Experience** T-04: Redirect the paths agents guess. Draft `ax/fixes/redirects.md`.

(T-05, a start-URL warning on `/features/crawl`, is in `ax/tasks.json`.)

## 7. What was set up

- 5 plain prompts and 4 Agent Preference evals (8 prompts), all run.
- 20 evals (10 API, 10 SDK), 8 run. Agents passed 9 of 20 without the docs (API 2 of 10, SDK 7 of 10), so those weren't run; 3 failed-without-docs API evals were left over the 5-per-surface pick limit.
- Replacement round: after agents passed evals without the docs, 9 evals were replaced or reworded once with harder tasks (QS-01, QS-02, WF-01, WF-07, QS-04, QS-06, WF-10, WF-12 and WF-13; QS-04 only had its prompt name the SDK). The SDK surface was still short of 5, so it ran 3.
- Operations no eval covers: SDK `AsyncFirecrawl` and `map`; for the API every listed operation is covered by some eval, but several of those evals were not run.
- Files: `ax/setup/prompts.json`, `ax/setup/evals.json`, `ax/setup/questions.json`, `ax/setup/pretest.json`.

## 8. Limits

- Auto mode: yes. User's reply: "Yes to auto mode, with a limit of 40 runs. Test only Claude Code, in Docker with my Claude login, model claude-sonnet-5-5. Trying the setup commands on this machine and asking the prompts without the web is fine." 21 runs were run, under the limit. Agents, model and picks were the defaults.
- Agent: Claude Code only, `claude-sonnet-5-5`, Docker (`isolation: docker`, runner `lightsage-cli`). Codex, OpenCode and Pi were not asked for. One run per eval, so every result is a sample.
- Setup (`pretest.py check`): "sdk: agents passed 7 of 10 evals without the docs, which leaves 3 to run, after replacing the easiest". The no-docs answers were graded by subagents, and the first API grader had not opened every criterion's source before the rerun (the regrade did). The first set of no-docs answers differed from the second (the first, graded loosely, had 9 of 10 API evals passing; the second, with sources opened, had 2 of 10). So no-docs results vary between samples.
- Graders: subagents (`graded_by: subagent`). The first grader did not open source pages or run `openapi_summary.py`; a second grader on a different model (Opus) rechecked every grade with the sources open and agreed with all 8 verdicts. No criterion was changed after the runs.
- From `check_results.py`: the Lightsage CLI's own judge said QS-03 failed where we graded pass. Problems no criterion covers (`noted`): QS-03 written from memory with no docs fetched; WF-01 leaves out the migration page's optional index.html pattern; WF-02 suggests registering the webhook in a dashboard, which the docs don't describe; WF-11 calls the shut-down v1 base URL; WF-14's install criterion is borderline because the agent only told the user to run pip.
- Criteria in several evals cite `/api-reference/introduction`, which the docs mark as superseded by the v2 introduction.
- Nothing was called against the live API (no keys), so claims about responses come from the OpenAPI spec and docs pages. After review, the live v1 410 reply was checked: it already names `/v2` and the migration guide, so the draft no longer asks for it.
- Run date: 2026-12-23. The run's traces for prompt answers hold only searches, not the fetched pages' contents.

## 9. Run this with more agents

OpenAX is made by Lightsage. A local run can't show how many agents and models behave from clean cloud sandboxes, how results shift across repeated runs, or how they change week to week. `ax/lightsage-bundle.json` sets all of this up in a new Lightsage workspace in one import: https://app.lightsage.com/welcome/openax?domain=firecrawl.dev
