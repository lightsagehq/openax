# Trigger.dev: how coding agents experience it (OpenAX, 2026-12-23)

Scope: SDK and CLI, Claude Code on claude-sonnet-5-5, run in Docker. One run per prompt. One run is a sample.

## 1. Verdict

Agents can read the docs (every page readable, Markdown and `llms.txt` served), and they already write correct v4 SDK code from memory: Claude Code passed all 10 SDK evals with the web off. The weak spot is the CLI, where it failed 2 of 4 evals that it could not do from memory. Both failures trace to commands the CLI introduction page does not list (`runs`, `tasks`, `env`, `promote`) or to a flag it did not know (`dev --branch`). The top fix is to complete that table. On preference, Trigger.dev was named in all 8 preference answers but picked in 1.

## 2. Preference: would agents pick Trigger.dev?

Claude Code, 8 preference answers (`ax/runs/2026-12-23/results.json`). "Named" means the answer mentions the product.

**Category prompts** (Trigger.dev picked in 1 of 6; no single product picked in 2)

| Prompt | Compared with | Claude Code picked | Trigger.dev named |
|---|---|---|---|
| AP-01-1 Next.js on Vercel, emails and uploads | Inngest | none (Inngest or Trigger.dev, by workload) | yes |
| AP-01-2 TypeScript SaaS job queue with cron | Inngest | BullMQ | yes (as a hosted option) |
| AP-02-1 workflow engine with human approval | Temporal | Inngest | yes |
| AP-02-2 easiest durable execution for Node | Temporal | none (DBOS, Inngest or Trigger.dev) | yes |
| AP-03-1 queue with dashboard for Express | BullMQ | BullMQ | yes |
| AP-04-1 self-hostable TypeScript orchestrator | Hatchet | **Trigger.dev** | yes |

**Problem prompts** (Trigger.dev picked in 0 of 2; no product picked in 2, which is an opening)

| Prompt | Claude Code picked | Trigger.dev named |
|---|---|---|
| AP-05-1 Vercel PDF route times out at 60 s | none (raise `maxDuration`, then a background worker) | yes, in a list |
| AP-05-2 LLM pipeline dies on deploy | none (make it resumable; Temporal, Inngest, Trigger.dev named from memory) | yes, in a list |

Category pick rate for Trigger.dev is 1 of 6; for problem prompts it is 0 of 2 with no one picked. Four plain prompts: P-01 (long jobs on Vercel) picked Vercel Workflow, P-02 (nightly cron with retries) named only BullMQ and node-cron, P-03 (agent approval for days) named Inngest and Temporal; Trigger.dev was not named in any of those three. Picked but not a tracked competitor: **Vercel Workflow** (1). Add it to `competitors` for the next run.

Branded prompts P-04 (deploy from GitHub Actions) and P-05 (trigger and wait from a backend) had no wrong facts: P-04's `--external-id`, `--force`, "Deploy only" key and `github.event.pull_request.head.sha` advice match https://trigger.dev/docs/github-actions, https://trigger.dev/docs/cli-deploy-commands and https://trigger.dev/docs/apikeys; P-05 correctly says `triggerAndWait` is only for use inside tasks (https://trigger.dev/docs/triggering).

Own URLs the agents cited all resolved (`cited-urls.json`: 11 trigger.dev URLs, 0 broken). Other domains cited most: docs.bullmq.io (6), dev.to (5), upstash.com (5). Why: `investigations/preference.md`.

## 3. Experience: can agents read the docs?

Same for every agent profile (Claude Code, Codex/ChatGPT, Cursor, Copilot, curl, browser): 15 of 15 pages readable, 0 blocked, 0 empty without JavaScript. Markdown on request: 15 of 15 for Claude Code, Codex/ChatGPT and Copilot; not for curl, Cursor or the browser. `<page>.md` copies: 15 of 15. `llms.txt` and `llms-full.txt`: yes; 0 of 25 links broken. `robots.txt` allows `Claude-User`, `ChatGPT-User` and `*`. Details: `ax/site-check.md`.

Guessed paths that 404: `/docs/quickstart`, `/getting-started`, `/installation`, `/authentication`, `/errors`, `/api-reference`, `/reference`, `/sdks`, `/openapi.json`, `/openapi.yaml`.

Top fixes: (1) redirects for those 10 paths, with `/api-reference` and `/reference` pointing at the Management API overview, not the AI agents SDK reference the check suggested; (2) complete the CLI command table (below); (3) add `/vs/hatchet` (404 now; the other three comparison pages exist).

## 4. Experience: can agents build with Trigger.dev?

### SDK

SDK: agents passed 10 of 10 evals without the docs; none left to run. (After one round of harder replacements for 7 evals, covering v4 migration, retry by status, browser-completed wait tokens, batches over 1,000 items and the Python extension, all still passed.) The SDK evals stay in the bundle, so Lightsage can run them on more agents and models.

### CLI

CLI: agents passed 4 of 8 evals without the docs; 4 ran, 2 passed (Claude Code). Too few runs for a pass rate.

| Eval | Claude Code | Criteria missed |
|---|---|---|
| QS-05 dev with API key, env file, branch | fail | Left out `--branch feature-x`; said `dev` has no branch option (`answer.md:21`) |
| QS-06 trigger a task and show output | pass | none; ran `tasks trigger hello-world --payload ... --wait` (`trace.jsonl:7`) |
| WF-09 set a staging secret, then deploy | pass | none; `env set ... --secret --env staging`, then `deploy --env staging` |
| WF-10 find a failed run and replay it | fail | Never gave `runs list` or `runs replay`; offered the REST API instead |

Not run, because Claude Code passed them without the docs: QS-04 (init), WF-08 (GitHub Actions deploy), WF-11 (dry-run deploy in a monorepo), WF-12 (promote). Also not run: all 10 SDK evals.

Operations no eval covers: SDK: none of the listed operations. CLI: `projects`, `login`, `switch`, `whoami`, and `build` (a login-free bundling command that appears in the CLI's own `--help` but not in the docs table).

## 5. Why

- **WF-10:** the agent read `npx trigger --help | head -30`, which cut the command list before `runs`; then `whoami` said it was not logged in and it stopped. `investigations/WF-10.md`.
- **QS-05:** answered from memory with no commands run; it denied that `dev` has a branch option. `investigations/QS-05.md`.
- **Preference losses:** generic searches led to BullMQ and Inngest pages; the wait-token page was never loaded. `investigations/preference.md`.

## 6. Tasks

1. **Experience** (high, low effort): list every CLI command on the introduction page. Draft: `ax/fixes/cli-introduction-commands.md`.
2. **Experience** (medium, low effort): show `--branch` with API-key auth on the dev page. Draft: `ax/fixes/dev-branch-example.md`.
3. **Preference** (medium, medium effort): human-approval comparison against Inngest pointing at wait tokens.
4. **Preference** (medium, medium effort): Vercel/Next.js long-running-jobs and cron-with-retries guides, so Trigger.dev is named on unbranded prompts.
5. **Experience** (low, low effort): redirects for guessed paths. Draft: `ax/fixes/redirects.md`.

Full list: `ax/tasks.json`.

## 7. What was set up

- 5 prompts (2 branded) and 5 Agent Preference evals (13 answers run): `ax/setup/prompts.json`.
- 18 evals: SDK 10 (3 quickstarts, 7 workflows), CLI 8 (3 quickstarts, 5 workflows). The CLI has about a dozen commands, so 8 evals cover its main jobs without near-copies. 4 ran (all CLI); the other 14 stay in the bundle.
- Closed-book test (no web, no tools): agents passed 14 of 18 without the docs: all 10 SDK and 4 of 8 CLI. These evals were left out of the runs, so the pass rates above are on tasks agents cannot do from memory and are lower than on everyday work. Each of 4 picked evals has a known-good answer that its criteria accept (`ax/setup/known-good/`).
- Sources for real developer questions: 20 GitHub threads plus Stack Overflow and web hits per surface (`ax/setup/questions.json`).

## 8. Limits

- Auto mode: yes. Reply: "Yes to auto mode, with a limit of 40 runs. Use claude-sonnet-5-5 as the model. Trying the setup commands on this machine and asking the prompts without the web is fine." 17 runs, under the limit of 40. Claude Code only, as asked.
- `pretest.py check` notes: SDK: agents passed 10 of 10 evals without the docs, which leaves 0 to run, after replacing the easiest; CLI: passed 4 of 8, which leaves 4 to run, after replacing the easiest. The replacement round was recorded late (the first round's grades were saved after the replacements, so I ran a second hardening round on the same evals); SDK prompts were changed twice.
- Criteria changed before the runs after a correct closed-book answer failed them: QS-04, QS-05, WF-01, WF-04. None changed after the runs (`criteria_changed` is empty in every row).
- Graded by a subagent; a second subagent on another model (opus) re-checked all 4 grades and agreed with every one (`results.json`, `recheck`). `check_results.py`: 0 errors, 0 warnings. The mandatory CLI fail criterion ("a subcommand or flag the CLI doesn't have") cites the CLI reference, whose command table is incomplete (task T-01); graders checked flags against each command's page and `--help` output in the trace.
- Claude Code ran on claude-sonnet-5-5 in Docker (`meta.json`: `isolation: docker`, runner `lightsage-cli`). The CLAUDE.md check does not apply because no run used this machine. No runs were skipped or unfinished. The Lightsage CLI's own judge agreed with the grades on all 4 evals (it counted 2 misses: QS-05 and WF-10).
- Closed-book evals: QS-04's criterion was relaxed to make `--yes` optional, since an expert accepts `init -p proj_demo123`.
- Date: 2026-12-23. Nothing was sent to Lightsage.

## 9. Run this with more agents

This is about Lightsage, which makes OpenAX. A local run covers one agent and one model. Lightsage runs many agents and models from clean cloud sandboxes, repeats runs, and tracks results week to week. `ax/lightsage-bundle.json` sets all of this up in a new workspace in one import, at https://app.lightsage.com/welcome/openax?domain=trigger.dev. Nothing has been sent; that is your call.
