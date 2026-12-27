# Stripe

Large company · SDK and CLI · Claude Code on `claude-sonnet-5-5` · 2026-12-23

Stripe was picked in 8 of 12 preference answers, so agents already choose it. Building is the weak spot: in all 3 runs that touched Checkout or PaymentIntents, Claude Code installed the current SDK and still sent `payment_method_types`, which that SDK removed, without opening a docs page: it wrote it in a new app and kept it from the start code in two upgrades. SDK 1 of 5, CLI 3 of 4.

Read the report: [`ax/runs/2026-12-23/report.md`](ax/runs/2026-12-23/report.md)

Top tasks:

1. Mark payment_method_types as removed on the create reference pages and in a migration page (SDK v23 / v16)
2. Publish an AGENTS.md and link it from llms.txt with the do and don't list for the SDKs and CLI
3. Publish a page on Stripe's merchant-of-record option with fees, tax scope and who is the seller, with a Markdown copy

Draft fixes in [`ax/fixes/`](ax/fixes/): [`agents-md.md`](ax/fixes/agents-md.md), [`cli-install-markdown.md`](ax/fixes/cli-install-markdown.md), [`payment-method-types-removed.md`](ax/fixes/payment-method-types-removed.md), [`redirects.md`](ax/fixes/redirects.md).

One run per eval on one agent and model, so each result is a sample. See [the examples index](../README.md) for what each file is.
