# Shopify

Large company · MCP and docs · Claude Code on `claude-sonnet-5-5` · 2026-12-23

In the two MCP failures the agent made no tool call: it wrote plausible GraphQL from memory and never used Shopify's Dev MCP server. The three docs failures each left out a figure that is on the page (the 2,000-point Standard bucket, the 25,000-object pagination cap, the 90-day refresh token), because the agent answered from search snippets without opening it. MCP 3 of 5, docs 2 of 5. Picked in 2 of 8 preference answers.

Read the report: [`ax/runs/2026-12-23/report.md`](ax/runs/2026-12-23/report.md)

Top tasks:

1. Tell agents when to call the Dev MCP tools, and list them
2. Put the rate-limit, pagination and token figures at the top of their pages
3. Fix the three changelog links that 404 and add redirects for guessed paths

Draft fixes in [`ax/fixes/`](ax/fixes/): [`headline-facts.md`](ax/fixes/headline-facts.md), [`mcp-when-to-call.md`](ax/fixes/mcp-when-to-call.md), [`redirects.md`](ax/fixes/redirects.md).

One run per eval on one agent and model, so each result is a sample. See [the examples index](../README.md) for what each file is.
