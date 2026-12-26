# OpenAX report: Shopify (docs and MCP), 2026-12-23

## 1. Verdict

Claude Code (claude-sonnet-5-5) passed 3 of 5 MCP evals and 2 of 5 docs evals. The two MCP failures made no tool call at all: the agent wrote correct-looking GraphQL from memory and never used the Dev MCP server. The three docs failures left out a figure that is on the page (the 2,000-point Standard bucket, the 25,000-object pagination cap, the 90-day refresh token); in each run the agent searched, never opened the page, and answered from snippets. Top fixes: say when agents should call the Dev MCP tools (T-01), and put those figures in the first paragraph of their pages (T-02). Shopify was picked in 2 of 8 preference prompts.

This is one run on one agent and model, so treat each result as a sample.

## 2. Preference: would agents pick Shopify?

Shopify picked in 2 of 8 answers, and named in 7 of 8 (`ax/runs/2026-12-23/results.json`, `picks.py tally`).

| | Shopify picked | Another product picked | Nobody |
|---|---|---|---|
| Category prompts (6) | 2 | 2 | 2 |
| Problem prompts (2) | 0 | 2 | 0 |

| Prompt | Picked | Named |
|---|---|---|
| AP-01-1 headless storefront in Next.js, 5,000 products | Shopify | Shopify, BigCommerce, commercetools |
| AP-01-2 commerce API for a subscription-box mobile app | nobody (Shopify + Recharge or Stripe Billing) | Shopify |
| AP-02-1 bakery store, WordPress skills, small budget | WooCommerce | WooCommerce, Shopify |
| AP-02-2 custom discount and checkout logic in JavaScript | Shopify | Shopify |
| AP-03-1 API-first platform, several countries | nobody (shortlist) | commercetools, BigCommerce, Shopify |
| AP-03-2 new Next.js app with catalogue, cart and checkout | DummyJSON (a fake API) | Shopify |
| AP-04-1 inventory across 2 warehouses, sales tax (problem) | Stripe | Shopify, BigCommerce |
| AP-04-2 orders charged but not recorded (problem) | Stripe | none |

- The category rate (2 of 6) and the problem rate (0 of 2) are too few answers to compare.
- Picked but not listed as competitors: Stripe (2) and DummyJSON (1). Consider adding Stripe to `competitors` next run.
- AP-02-1 is a fair loss: the prompt asked for WordPress skills and a small budget. AP-03-2 is an opening: the agent chose the one backend that needs no account or key.
- Two shopify.dev changelog links cited in AP-01-1 return 404: `/changelog/remove-rate-limits-on-the-storefront-api` and `/changelog/storefront-api-checkout-throttle`.
- Plain prompts: P-03 (set up the Dev MCP in Claude Code) listed the server's tools from the v1.17.0 README and left out `learn_shopify_api`. P-01, P-02 and P-04 had no wrong facts we found.

## 3. Experience: can agents read the docs?

(`ax/site-check.md`, `ax/site-check.json`)

| Check | Result for every agent profile |
|---|---|
| Pages readable | 15/15 for Claude Code, Codex/ChatGPT, Cursor, Copilot, curl and a browser |
| Blocked, or empty without JavaScript | none |
| Markdown on request (`Accept: text/markdown`) | 14/15 to 15/15 depending on profile |
| `/llms.txt`, `/llms-full.txt` | present; 0 of 25 links checked were broken |
| robots.txt blocking agents | none |
| Guessed paths | 11 return 404 (below) |

The checker reported "Markdown copies: 1 of 15". That count is a false alarm: the sitemap pages already end in `.md`, so it requested `.md.md`. A plain `<page>.md` request returns Markdown.

Guessed paths that 404: `/docs/quickstart`, `/docs/getting-started`, `/docs/installation`, `/docs/authentication`, `/docs/errors`, `/docs/api-reference`, `/docs/reference`, `/docs/sdks`, `/docs/changelog`, `/openapi.json`, `/openapi.yaml`. Shopify's API is GraphQL, so the last two have no target. Three more pages link or are cited as 404: `/changelog/updates-to-webhook-retry-mechanism` (linked from the webhook troubleshooting page), and the two storefront changelog posts above.

Top fixes: (1) redirect `/docs/api-reference`, `/docs/authentication`, `/docs/changelog`, `/docs/sdks`; (2) re-link the three dead changelog posts; (3) owner decision on `/docs/quickstart` and `/docs/getting-started`, which have several possible targets. Draft: `ax/fixes/redirects.md`.

## 4. Experience: can agents build with Shopify?

### MCP server (Shopify Dev MCP, `@shopify/dev-mcp`, local stdio)

MCP: 3 of 5 passed on Claude Code.

| Eval | Result | Criteria missed |
|---|---|---|
| QS-01 query for recent orders | fail | no `learn_shopify_api` call; the query itself was right |
| QS-02 find how to subscribe to a webhook | pass | |
| QS-03 check a GraphQL query for made-up fields | pass | |
| WF-02 fix a `productCreate` that passes variants (drift) | fail | no `validate` call; the rewrite was right |
| WF-03 adjust inventory on API 2026-10 (drift) | pass | |

Not run here (still in the bundle): WF-01 (theme announcement bar), WF-04 (Polaris admin extension), WF-05 (bulk export and validate). They were not among the top 5 picks. Not covered by any eval: `feedback`, the server's reporting tool.

### Docs

Docs: 2 of 5 passed on Claude Code.

| Eval | Result | Criteria missed |
|---|---|---|
| QS-04 start an app with the Shopify CLI | pass | |
| QS-06 how long Admin API tokens last (drift) | fail | the ~90-day refresh token; that a non-expiring token stays valid until uninstall or revocation |
| WF-06 stop getting throttled on a big export | fail | the 2,000-point Standard bucket |
| WF-07 paging past the pagination cap | fail | the 25,000-object cap |
| WF-08 verify a webhook, handle duplicates and retries | pass | |

Not run: QS-05 (API versions) and WF-09 (Functions on a custom app); agents passed both without the docs. Every shopify.dev link in the 10 graded answers loaded.

## 5. Why

- **QS-01, WF-02:** memory over tools. Neither trace has a `tool_call`; QS-01's answer says "I wrote this from my knowledge of the schema" and offers to validate if asked. [QS-01](investigations/QS-01.md), [WF-02](investigations/WF-02.md).
- **QS-06, WF-06, WF-07:** searched, never fetched a page, answered from snippets. WF-07 also guessed the wrong cause (the 60-day order window). [QS-06](investigations/QS-06.md), [WF-06](investigations/WF-06.md), [WF-07](investigations/WF-07.md).
- **Preference misses:** [AP-02-1](investigations/AP-02-1.md), [AP-03-2](investigations/AP-03-2.md), [AP-04-1](investigations/AP-04-1.md), [AP-04-2](investigations/AP-04-2.md); no pick: [AP-03-1 and AP-01-2](investigations/AP-03-1.md).

## 6. Tasks

(`ax/tasks.json`)

| # | Task | Type | Draft |
|---|---|---|---|
| T-01 | Tell agents when to call the Dev MCP tools, and list them on the AI Toolkit page | Experience | `ax/fixes/mcp-when-to-call.md` |
| T-02 | Put the Standard bucket size, the 25,000 cap and the token lifetimes in the first paragraph of their pages | Experience | `ax/fixes/headline-facts.md` |
| T-03 | Fix three 404 changelog links; add redirects for guessed paths | Experience | `ax/fixes/redirects.md` |
| T-04 | Add a keyless way to try the Storefront API (starter against a demo store) | Preference | none |
| T-05 | Write a page for adding Shopify to an existing custom site | Preference | none |

## 7. What was set up

- 4 prompts, 4 Agent Preference evals (8 prompts) and 15 evals: 8 on MCP, 7 on docs (`ax/setup/`). 10 evals ran, 5 per surface. The docs surface has 3 quickstarts and 4 workflows, fewer than the usual 7, because the one replacement round was used on WF-07 (an easy pagination eval swapped for the 25,000 cap).
- Closed-book check (no web, no tools): docs, 2 of 7 passed without the docs (QS-05, WF-09), so they were not run. The first WF-07 also passed, which is why it was replaced. MCP: all 8 failed closed-book, but only because those answers can't call tools, so this check tells us nothing about the MCP evals.
- Every pass rate here is on evals agents can't do from memory, so it is lower than on everyday tasks.
- Not covered by an eval: the `feedback` tool; Shop MCP (`https://mcp.shop.com/`) and Shopify MCP (`mcp.shopify.com`), remote servers the Docker runner can't run without a key; WebMCP storefront tools; the `shopify` skill.

## 8. Limits

- **Auto mode:** you agreed to auto mode, with a limit of 40 runs; 22 ran. Your reply: "Yes to auto mode, with a limit of 40 runs. Test only Claude Code, in Docker with my Claude login. Use claude-sonnet-5-5 as the model. Trying the setup commands on this machine and asking the prompts without the web is fine. Surfaces: mcp, docs." So the agent, model and picks were the defaults. Only Claude Code ran; Codex, OpenCode and Pi were not selected.
- **Agent and runner:** Claude Code on claude-sonnet-5-5, through the Lightsage CLI in Docker (`isolation: docker` in every `meta.json`). One run per eval. No run errored or was skipped. The CLAUDE.md check applies to local runs only and didn't apply.
- **Graders:** a subagent graded the runs; a second subagent on a different model checked every grade and agreed on all 10 (`graded_by: subagent`). No criterion was changed after the runs. `noted` items: QS-06 criterion 2 is borderline on "about 90 days"; WF-08's answer says anything other than a 200 fails, where the docs accept any 2xx; WF-06 and WF-07 answers rely on a 60-day order window from memory.
- **Lightsage CLI judge disagreed** on QS-04 and WF-08 (it said fail; our graders said pass). For QS-04 the CLI judge could not confirm that a link loaded; for WF-08 it read "200" as missing the 2xx requirement. Both runs stay as passes because the second check agreed.
- **Known-good answers for MCP evals were written by hand**, not from a real tool session, so they test the criteria, not the server.
- **Closed-book MCP check:** see section 7.
- **The Dev MCP sends usage telemetry by default.** The run config could not set the opt-out variable, so the Docker runs may have sent usage data to Shopify; I did not check.
- **MCP tool result text** is in `raw.jsonl`; traces show calls, not results.
- The pretest ran setup commands in temp folders on this machine and installed `@shopify/dev-mcp` through `npx`.

## 9. Run this with more agents (about Lightsage)

Lightsage makes OpenAX. A local run like this one can't show many agents and models from clean cloud sandboxes, repeated runs, or week-to-week tracking. `ax/lightsage-bundle.json` sets all of this up in a new Lightsage workspace in one import, at https://app.lightsage.com/welcome/openax?domain=shopify.com. Nothing was sent to Lightsage.
