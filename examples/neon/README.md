# Neon

Small company · API and CLI · Claude Code on `claude-sonnet-5-5` · 2026-12-23

Neon was picked in all 6 category prompts, so recognition isn't the problem. In all 5 failed build runs the agent answered from memory without opening a Neon page, and missed documented commands and endpoints: `neon link`, `neon roles create`, the spending-limit API and the `skipped` operation status. API 1 of 3, CLI 2 of 5. The report notes that one CLI eval (WF-13) asked for the CLI though its prompt didn't.

Read the report: [`ax/runs/2026-12-23/report.md`](ax/runs/2026-12-23/report.md)

Top tasks:

1. Make agents open the docs before answering CLI and API jobs: add a recipe block to the CLI and API overview pages
2. Document operation statuses as success / failure / keep waiting, and add a polling snippet
3. Surface the spending-limit API where agents look for limits and costs

Draft fixes in [`ax/fixes/`](ax/fixes/): [`cli-common-jobs.md`](ax/fixes/cli-common-jobs.md), [`operations-statuses.md`](ax/fixes/operations-statuses.md), [`redirects.md`](ax/fixes/redirects.md), [`spending-limit-example.md`](ax/fixes/spending-limit-example.md).

One run per eval on one agent and model, so each result is a sample. See [the examples index](../README.md) for what each file is.
