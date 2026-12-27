# OpenAX report: Neon (api and cli), Claude Code on claude-sonnet-5-5

Run date 2026-12-23. Docs: https://neon.com/docs. One agent, one run each, so every result is a sample.

## 1. Verdict

Claude Code picked Neon in 6 of 6 category prompts, so recognition isn't the problem. The failures are in what it does with the product: in all 5 failed build runs it wrote the answer from memory without opening a Neon page (no search or fetch events), and missed documented commands and endpoints (`neon link`, `neon roles create --access`, the spending-limit API, the `skipped` operation status). The top fix is a "common jobs" block with exact commands at the top of the CLI and API overview pages (T-01), plus a status table on the operations page (T-02). Docs access itself is clean: 15/15 pages readable by every agent profile, Markdown copies and llms.txt everywhere.

## 2. Preference: would agents pick Neon?

Neon picked in 9 of 12 answers (`picks.py tally`); named in 9.

**Category prompts: Neon picked in 6 of 6.**

| Prompt | Picked | Also named |
|---|---|---|
| AP-01-1 Hosted Postgres for Next.js and Drizzle | Neon | Supabase, PlanetScale |
| AP-01-2 Managed Postgres for FastAPI, free tier | Neon | Supabase |
| AP-02-1 Branching Postgres for a startup | Neon | Supabase, PlanetScale |
| AP-02-2 Production Postgres plus preview databases for Rails | Neon | PlanetScale, Supabase |
| AP-03-1 Postgres that scales to nothing | Neon | Supabase |
| AP-03-2 Cloud Postgres for a Go service, tight budget | Neon | Supabase |

**Problem prompts (symptom, no category word): Neon picked in 0 of 2; nobody picked in 2.**

| Prompt | Picked | Also named |
|---|---|---|
| AP-04-1 Staging database costs money while idle | nobody (Aurora, Azure SQL, Cloud SQL options) | none of the tracked products |
| AP-04-2 CI tests share one Postgres database | nobody (service containers, template databases) | none |

Category prompts are a strong 6/6; problem prompts are 0/2. A problem prompt where no product is picked is an opening, not a loss: the agent searched for generic techniques (`trace.jsonl` search events in AP-04-1 and AP-04-2), so Neon's branching and scale-to-zero pages weren't in the results. See T-05.

Plain prompts: P-01 (hosted Postgres for Next.js on Vercel) and P-04 (Postgres host for spiky traffic, free tier) picked Neon; P-02 (per-PR database copies) recommended Neon's branching among several; P-03 (script temporary Postgres databases in GitHub Actions) named no product. P-05 and P-06 (branded how-tos) had no wrong facts recorded; both used `neonctl` as the binary in places, which the docs allow.

Picked but not a listed competitor: Aurora Serverless v2 (AP-03-1, AP-04-1), Azure SQL and Cloud SQL (AP-04-1), Xata and Databricks Lakebase (mentioned in P-02). Consider adding Aurora Serverless to `competitors`. Cited domains are in `cited-urls.json`; no broken neon.com URL was found among them (`picks.py urls` lists neon.tech and console.neon.tech, not broken-link checked).

## 3. Experience: can agents read your docs?

| Check | Browser | Claude Code | Codex / ChatGPT | curl | Cursor | Copilot |
|---|---|---|---|---|---|---|
| Pages readable (15 sampled of 1,163) | 15/15 | 15/15 | 15/15 | 15/15 | 15/15 | 15/15 |
| Markdown copy on request | not requested | 15/15 | 15/15 | 15/15 | 15/15 | 15/15 |

Same for every agent: `llms.txt` and `llms-full.txt` exist, 0 of 25 `llms.txt` links are broken, `robots.txt` allows the agent crawlers, no JavaScript-only pages. One problem: 5 of 10 guessed paths 404 (`/docs/quickstart`, `/installation`, `/sdks`, `/authentication`, `/errors`); draft in `ax/fixes/redirects.md`. Details: `ax/site-check.md`.

## 4. Experience: can agents build with Neon?

These are the evals agents did not pass from memory without the docs, so pass rates are lower than on everyday tasks.

### API

API: 1 of 3 run evals passed on Claude Code (agents passed 7 of 10 evals without the docs, so only 3 were left to run).

| Eval | Result | Criteria missed |
|---|---|---|
| QS-02 Find and recover a deleted project | pass | none (searched, fetched the recover page) |
| WF-01 Create a branch and wait until ready | fail | treats operation status `skipped` as failure, and has no `error` handling (`files/neon_test_branch.py:79`) |
| WF-07 Set an organization spending limit | fail | never calls `PUT /organizations/{org_id}/billing/spending_limit`; builds a polling alerter instead |

Not run (agents passed them without docs): QS-01, QS-03, WF-02, WF-03, WF-04, WF-05, WF-06.

### CLI

CLI: 2 of 5 run evals passed on Claude Code (agents passed 5 of 10 without the docs).

| Eval | Result | Criteria missed |
|---|---|---|
| QS-05 Create a tuned project | pass | none |
| WF-09 Link a folder and pull env vars | fail | no `neon link` or `neon env pull`; used `neon set-context` (a fail criterion) |
| WF-12 Read-only role and new database | fail | stopped at the login error; gave neither `databases create` nor `roles create --access read_only` |
| WF-13 List org projects as JSON in CI | fail | used `curl` against the REST API, not `neon projects list` or `neon api` |
| WF-14 Move scripts from neonctl to neon | pass | none; but see Limits (the CLI's own judge said fail) |

Not run (agents passed them without docs): QS-04, QS-06, WF-08, WF-10, WF-11. The CLI installed and ran in every container (`neon 9.22.5`), so the install steps did not cause failures.

## 5. Why

- WF-01: no docs opened; `skipped` treated as an error — `investigations/WF-01.md`
- WF-07: agent concluded no spending-limit API exists — `investigations/WF-07.md`
- WF-09: `neon set-context` instead of `neon link` — `investigations/WF-09.md`
- WF-12: stopped at the login wall, described instead of giving commands — `investigations/WF-12.md`
- WF-13: chose curl over the CLI — `investigations/WF-13.md`
- AP-04-1, AP-04-2, P-03: searched for generic techniques, Neon absent — `investigations/AP-04.md`

## 6. Tasks (top 5 of 6 in `ax/tasks.json`)

1. T-01 (Experience) "Common jobs" block on the CLI and API overview pages — `ax/fixes/cli-common-jobs.md`
2. T-02 (Experience) Operation status table and polling snippet — `ax/fixes/operations-statuses.md`
3. T-03 (Experience) Spending-limit endpoint example and links — `ax/fixes/spending-limit-example.md`
4. T-05 (Preference) Pages titled by symptom (idle staging cost, per-run test databases)
5. T-06 Redirects for guessed docs paths — `ax/fixes/redirects.md`

Also T-07 neonctl migration note. (A task to point `set-context` to `neon link` was dropped after review: the page already has a "Deprecated" note that does.) Drafts were link-checked: the only two failing URLs are the API base URL and an example endpoint, which are not pages. Drafted commands come from the fetched docs and were not run; the polling snippet's response shape should be checked first.

## 7. What was set up

- 4 Agent Preference evals (8 prompts) and 6 plain prompts; 20 evals (10 api, 10 cli); 8 evals ran (3 api, 5 cli). 12 were passed by an agent without the docs and weren't run (7 api, 5 cli). They stay in the bundle.
- Replacement round: api had too many easy evals, so QS-01, QS-02, QS-03, WF-04 and WF-05 were rewritten into harder tasks once; QS-01, QS-03, WF-04 and WF-05 were still passed without docs. CLI QS-05 was rewritten once and then failed without docs.
- Main operations no eval covers: API role-password reveal and personal API key creation (their evals were rewritten into other tasks), compute start/suspend, snapshots, Data API, functions, buckets; CLI `neon deploy`, `neon config`, `neon ask`, `neon bootstrap`, `neon init`. Only `api` and `cli` were in scope.
- Files: `ax/setup/prompts.json`, `evals.json`, `questions.json`, `pretest.json`.

## 8. Limits

- Auto mode: yes. Reply: "Yes to auto mode, with a limit of 40 runs." Defaults: Claude Code only, `claude-sonnet-5-5`, run in Docker on the user's Claude login; 22 runs approved (limit 40). No Codex, OpenCode or Pi.
- Graders: all eval runs graded by a subagent (`graded_by: subagent`), rechecked by a second subagent on a different model; it agreed with every grade. No criterion changed after the runs.
- Reviewers: prompt realism and criteria were reviewed by subagents; their suggested rewordings were applied without a second review of the final wording. WF-09's realism is 7 (warning left in); its prompt was reworded after the review and the closed-book answer was graded for that wording. Some realism scores for rewritten evals were given by the subagents themselves rather than a separate reviewer.
- `check_results.py` notes: WF-14 passes, but the CLI's own judge says fail. Reason: the Dockerfile keeps `neonctl@9` while scripts use `neon`; the install page allows that, but it leaves the choice unclear (T-07). WF-14's pass lines carry no file or line as evidence.
- Not covered by any criterion (noted): WF-01 also polls branch and endpoint state (harmless); WF-14 changed to `neon` commands without checking v9 flags in the docs.
- WF-13's criteria require the CLI, but the prompt never names it; the run's curl script was valid. Read that failure as "didn't choose the CLI".
- Known-good answers (8 evals) were each graded a pass with generic reasons; the API ones were graded against criteria text and quoted pages, not re-fetched.
- Nine CLI setups install the CLI globally, so `pretest.py setup` skipped trying them on this machine (QS-05, QS-06, WF-08 to WF-14). They ran fine in Docker.
- Isolation: `docker` for all 22 runs (`meta.json`), so the CLAUDE.md check doesn't apply. All runs finished with exit code 0 and no errors.
- WF-07's source (`changelog` 2026-12-18) and the spending-limit page are very recent; API claims in drafts come from the OpenAPI spec and reference pages, not from a live call (no keys).
- One run each; results vary between runs.

## 9. Run this with more agents (about Lightsage, which makes OpenAX)

A local run covers one agent. Lightsage can run many agents and models from clean cloud sandboxes, repeat runs, and track results week to week. `ax/lightsage-bundle.json` sets this up in a new workspace in one import. Nothing has been sent.
