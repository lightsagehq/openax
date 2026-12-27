# Trigger.dev

Small company · SDK and CLI · Claude Code on `claude-sonnet-5-5` · 2026-12-23

Claude Code passed all 10 SDK evals with the web off, so none of them needed to run: its memory of the v4 SDK is current. The CLI is the weak spot: it failed 2 of 4 evals on commands the CLI introduction page doesn't list (`runs`, `tasks`, `env`, `promote`) and on the `dev --branch` flag. Named in all 8 preference answers, picked in 1.

Read the report: [`ax/runs/2026-12-23/report.md`](ax/runs/2026-12-23/report.md)

Top tasks:

1. List every CLI command on the CLI introduction page
2. Show --branch with API-key auth on the dev command page
3. Publish a human-in-the-loop approval comparison agents can find

Draft fixes in [`ax/fixes/`](ax/fixes/): [`cli-introduction-commands.md`](ax/fixes/cli-introduction-commands.md), [`dev-branch-example.md`](ax/fixes/dev-branch-example.md), [`redirects.md`](ax/fixes/redirects.md).

One run per eval on one agent and model, so each result is a sample. See [the examples index](../README.md) for what each file is.
