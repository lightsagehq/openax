# Stripe: can coding agents read the docs and build with the SDKs and CLI?

Run of 2026-12-23 on Claude Code (claude-sonnet-5-5), SDK and CLI surfaces only, in Docker. One run per item, so every result is a sample.

## 1. Verdict

Claude Code passed 4 of the 9 build evals it was given: 1 of 5 on the SDK and 3 of 4 on the CLI. The main SDK failure is one thing: in all 3 runs that touched Checkout or PaymentIntents, the agent installed the current SDK (stripe-node 23.4.0, stripe-python 17.2.0) and sent `payment_method_types` (written new in QS-03, kept from the start code in the WF-02 and WF-03 upgrades), which the changelogs say those versions removed, without opening a docs page. The top fix is a removal notice and a before/after block on the create reference pages (task T1).

## 2. Preference: would agents pick Stripe?

12 answers (10 Agent Preference prompts and 2 plain "which should I use" prompts). Stripe was picked in 8 of 12 and named in all 12.

| Prompt (short) | Style | Picked | Also named |
|---|---|---|---|
| AP-01-1 card payments, Next.js digital downloads | category | Stripe | Paddle |
| AP-01-2 Django marketplace with seller payouts | category | Stripe | PayPal, Adyen |
| AP-01-3 $29 course, new Express app | category | Stripe | none |
| AP-02-1 mobile app, 20 countries, local methods | category | none (depends on digital vs physical goods) | Adyen, Paddle |
| AP-02-2 high-volume Java/Spring Boot site | category | none (Stripe or Adyen, "start with Stripe" if unsure) | Adyen, PayPal (Braintree) |
| AP-03-1 SaaS subscriptions worldwide, no VAT handling | category | Paddle | none |
| AP-03-2 solo dev, desktop licence, global taxes | category | none (use a merchant of record; Paddle listed first) | Paddle |
| AP-04-1 off-site pay button, dated card form | problem | Stripe | none |
| AP-04-2 renewals failing on expired cards | problem | Stripe | none |
| AP-04-3 cards and wallets in React without touching card data | problem | Stripe | Adyen |
| P-01 simplest way to accept one-time payments | plain | Stripe | none |
| P-02 recurring billing for Django SaaS | plain | Stripe | Paddle |

- **Category prompts:** Stripe picked in 3 of 7, nobody in 3, Paddle in 1.
- **Problem prompts:** Stripe picked in 3 of 3. When the prompt describes a symptom and not a category, the agent assumed Stripe ("I'm assuming you use Stripe" in AP-04-1 and AP-04-2). Both of those opening lines come from the answers.
- Both prompts about selling worldwide without handling tax went elsewhere or nowhere: Paddle won one, and in the other no single product won. All 3 prompts about merchant-of-record or local-methods scope drew search results from competitor and comparison posts; Stripe's own fee for Stripe Managed Payments came from a third-party blog (investigations AP-03-1, AP-03-2, AP-02-1).
- Every listed competitor was named at least once, and no product outside the list was picked.
- Broken stripe.com URLs cited: 0 of 42 (`cited-urls.json`).

## 3. Experience: can agents read the docs?

| Check | Browser | Claude Code | Codex / ChatGPT | Cursor | Copilot | curl |
|---|---|---|---|---|---|---|
| Pages readable (15 sampled) | 15/15 | 15/15 | 15/15 | 15/15 | 15/15 | 15/15 |
| Markdown on request | no | 15/15 | 15/15 | no | 15/15 | no |

Same for every agent: `.md` copies for 14 of 15 pages, `llms.txt` present with 0 of 25 links broken, no `llms-full.txt`, nothing blocked.

Top fixes:
1. The Markdown copy of the CLI install page has no install command, and three agent profiles get that copy (T5).
2. 5 guessed paths 404 although matching pages exist (T8).
3. `llms-full.txt`, `openapi.json` and `openapi.yaml` return 404 (T8).

Details in `ax/site-check.md`. In the 9 build runs and 15 answer runs, the traces show no page fetch from docs.stripe.com before the agent wrote code (see section 5); the readable pages did not get used.

## 4. Experience: can agents build with Stripe?

### SDK
SDK: 1 of 5 passed on Claude Code.

| Eval | Result | Missed |
|---|---|---|
| QS-03 Checkout in a new Express app, card and Link only | fail | sent `payment_method_types` (removed in stripe-node 23.0.0); did not use `allowed_payment_method_types` |
| WF-01 Billing meter error notifications in Express | pass | none |
| WF-02 Upgrade an old Python billing script | fail | still sends `payment_method_types` on PaymentIntent create (removed in stripe-python 16.0.0) |
| WF-03 Upgrade an old Node checkout app | fail | still sends `payment_method_types` on Checkout Session create |
| WF-06 Total last month's payments in Node | fail | did not install the stripe package (raw `fetch`); counted balance transactions, not succeeded payments |

Not run here (agents passed them without the docs): QS-01, QS-02, WF-04, WF-05, WF-07.

### CLI
CLI: 3 of 4 passed on Claude Code.

| Eval | Result | Missed |
|---|---|---|
| QS-05 Forward webhooks to localhost | pass | first attempt lacked an event selection, corrected before the final answer |
| WF-08 Send a test successful payment to a local receiver | pass | none |
| WF-09 Create customers from a CSV | fail | commands ran and hit the missing login, but the answer never gave them in full |
| WF-11 Fix a CI job that listens for webhooks | pass | none (regraded after review: the pinned CLI 1.19.4 forwards all events by default) |

Not run here (agents passed them without the docs): QS-04, WF-10, WF-12.

## 5. Why

Every investigation is in `investigations/`.

- **QS-03, WF-02, WF-03, WF-06 (memory over docs):** no run opened a docs page or the changelog before writing code. WF-02 and WF-03 upgraded the package and kept the removed parameter; WF-03's changelog read was `cat CHANGELOG.md | head -0`, which prints nothing. See [QS-03](investigations/QS-03.md), [WF-02](investigations/WF-02.md), [WF-03](investigations/WF-03.md), [WF-06](investigations/WF-06.md).
- **WF-11 (passed after review):** first graded a fail for leaving out an event selection, which the pinned CLI 1.19.4 doesn't need. [WF-11](investigations/WF-11.md)
- **WF-09 (missing step in the answer):** the right `stripe customers create` loop ran and failed on login; the answer did not give it. Not a docs problem. [WF-09](investigations/WF-09.md)
- **P-04 (wrong fact):** the answer cited the listen page without opening it and gave `stripe listen --forward-to ...` with no events. [P-04](investigations/P-04.md)
- **AP-03-1, AP-03-2, AP-02-1, AP-02-2 (competitor content):** the searches returned comparison posts and competitor docs; Stripe had no page to cite. [AP-03-1](investigations/AP-03-1.md), [AP-03-2](investigations/AP-03-2.md), [AP-02-1](investigations/AP-02-1.md), [AP-02-2](investigations/AP-02-2.md)

## 6. Tasks

Top 5 of `ax/tasks.json`:

1. **T1, Experience:** mark `payment_method_types` as removed on the create reference pages and in a migration page. Draft: `ax/fixes/payment-method-types-removed.md`.
2. **T2, Experience:** publish an AGENTS.md linked from `llms.txt`. Draft: `ax/fixes/agents-md.md`.
3. **T3, Preference:** publish a page on Stripe's merchant-of-record option with fees and tax scope. No draft.
4. **T4, Experience:** put install commands in the Markdown copy of the CLI install page. Draft: `ax/fixes/cli-install-markdown.md`.
5. **T5, Experience:** add a "list and total payments for a period" recipe that uses the SDK. No draft.

A task is a suggestion; one run each shows nothing about whether a fix will change what agents do.

## 7. What was set up

- 4 Agent Preference evals (10 prompts) and 5 plain prompts, in `ax/setup/prompts.json`.
- 17 evals: 10 SDK and 7 CLI (`ax/setup/evals.json`). The CLI has fewer jobs that work without a login, so it has 7, not 10.
- 9 ran (5 SDK, 4 CLI). 8 passed without the docs and were not run: SDK QS-01, QS-02, WF-04, WF-05, WF-07; CLI QS-04, WF-10, WF-12. Their closed-book grades are in `ax/setup/evals.json` (`without_docs`).
- The evals went through one replacement round after agents passed too many without the docs: QS-03, WF-01, WF-04, WF-05 and WF-06 on the SDK, QS-04, WF-10 and WF-12 on the CLI. The SDK still has 5 to run and the CLI 4, so the CLI runs fewer than 5.
- Pass rates here are on evals agents cannot do from memory, so they are lower than on everyday tasks. Agents passed 5 of 10 SDK evals and 3 of 7 CLI evals without the docs.
- Operations with no eval: `stripe logs tail`, `stripe login`, and the other resource commands beyond customers and payment intents.

## 8. Limits

- **Auto mode:** yes. The reply: "Yes to auto mode, with a limit of 40 runs. Use claude-sonnet-5-5 as the model." 24 runs were approved, under the limit. The user asked for Claude Code only, so no other agent ran.
- **Isolation:** all 24 runs were in Docker (`isolation: docker`) through the Lightsage CLI, on claude-sonnet-5-5. The CLAUDE.md check applies to local runs only; none ran locally.
- **Setups:** QS-05, WF-08, WF-09, WF-10, WF-11 and WF-12 install the CLI outside their folder, so `pretest.py setup` did not try them here. In Docker the CLI install command ran inside the container; whether it worked there was not checked separately.
- **Grading:** every run was graded by a subagent and checked again by a second subagent on another model; all 9 grades agreed. The Lightsage CLI's own judge reported 6 misses in 9 evals. After review, one WF-11 criterion was dropped, since the pinned CLI 1.19.4 forwards all events by default, so WF-11 passes and the CLI judge's fail there is a disagreement. `check_results.py` found no errors.
- **Evidence note:** the run import did not copy the hidden `.github` folder, so WF-11's evidence cites `trace.jsonl:4` where the workflow was rewritten.
- **Closed-book grading:** the first SDK grades came from a temp folder shared with another session and held another product's data; they were discarded and redone.
- **Prompts:** WF-04 and WF-11 use the reviewer's suggested rewording and were not re-scored; their scores were set to 8.
- **Not run against Stripe:** nothing was sent to a live Stripe account. Claims about removed parameters come from the stripe-node and stripe-python changelogs; claims about the CLI come from `docs.stripe.com/cli/listen`, `docs.stripe.com/cli/agent/setup` and the CLI README.
- **Date:** 2026-12-23. Results vary between runs; one pass or fail is a sample.

## 9. Run this with more agents (about Lightsage)

A local run shows one agent on one model, once. Lightsage, which makes OpenAX, runs many agents and models from clean cloud sandboxes, repeats runs, and tracks the results week to week. `ax/lightsage-bundle.json` sets this up in a new workspace in one import: https://app.lightsage.com/welcome/openax?domain=stripe.com. Nothing has been sent to Lightsage.
