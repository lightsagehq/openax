# Examples

Five full OpenAX checks on real products, so you can see what a run produces
before you start one. Each folder holds the `ax/` folder the run wrote, minus
raw logs and local runner state.

| Product | Size | Surfaces | What the check found |
|---|---|---|---|
| [Stripe](stripe/) | Large | SDK, CLI | Sent `payment_method_types`, which the current SDKs removed, in all 3 Checkout or PaymentIntents runs: written new once, kept from the start code twice. SDK 1 of 5, CLI 3 of 4. Picked in 8 of 12 preference answers. |
| [Shopify](shopify/) | Large | MCP, docs | Never called the Dev MCP server in the two MCP failures, and answered docs questions from search snippets. MCP 3 of 5, docs 2 of 5. Picked in 2 of 8. |
| [Firecrawl](firecrawl/) | Mid | API, SDK | Fetched no docs page in any build run, so it kept using the v1 API after its shutdown. API 4 of 5, SDK 0 of 3. Picked in 1 of 11. |
| [Neon](neon/) | Small | API, CLI | Picked in every category prompt, but missed documented commands and endpoints. API 1 of 3, CLI 2 of 5. Picked in 9 of 12. |
| [Trigger.dev](trigger/) | Small | SDK, CLI | Passed all 10 SDK evals with the web off; failed on CLI commands the CLI introduction page doesn't list. CLI 2 of 4. Picked in 1 of 8. |

All five ran on 2026-12-23 with OpenAX 0.2.3 and Lightsage CLI 0.14.1. The
agent was Claude Code on `claude-sonnet-5-5`, in Docker, with no product API
keys, so build evals were graded on the code against the docs. Each eval ran
once, so every result is a sample, not a score.

The products were picked to cover a range of company sizes and surfaces. The
checks ran on public docs only; the companies didn't take part or review the
results. We checked the main failures in each report against the company's
own docs on the day of the run. Docs change, so some findings may already be
fixed.

## How to read one

Start with `ax/runs/2026-12-23/report.md`. The rest of the folder is what the
report points to:

| Path | What it is |
|---|---|
| `ax/runs/2026-12-23/report.md` | The report: verdict, preference, docs access, build results, fixes |
| `ax/runs/2026-12-23/results.json` | Every graded run, with each criterion and its evidence |
| `ax/runs/2026-12-23/investigations/` | Why each failure or loss happened, from the run's trace |
| `ax/runs/2026-12-23/claude-code/<eval>/` | The agent's answer, trace and files for the evals an investigation explains |
| `ax/site-check.md`, `ax/site-check.json` | Whether agents can fetch and read the docs pages |
| `ax/setup/evals.json`, `ax/setup/prompts.json` | The evals and preference prompts, with their criteria |
| `ax/setup/pretest.json` | Which evals the agent passed without docs, and so didn't run |
| `ax/fixes/` | Draft fixes for the top tasks |
| `ax/tasks.json` | Every task, ranked |
| `ax/lightsage-bundle.json` | The run in the form Lightsage imports |

Left out: raw agent logs, the without-docs answers, the researched developer
questions (`ax/setup/questions.json`, which quotes public issues), the list of
cited URLs (`ax/runs/<date>/cited-urls.json`; the reports give its counts), and
the runner's local state.
