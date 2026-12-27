# Firecrawl

Mid company · API and SDK · Claude Code on `claude-sonnet-5-5` · 2026-12-23

The docs are easy for agents to read, but in all 8 build runs Claude Code opened none of them. That worked where its memory was current (API 4 of 5) and failed where Firecrawl changed: it said a key is required when scrape now works without one, and it kept using the v1 API after its December 17, 2026 shutdown. SDK 0 of 3. Picked in 1 of 11 preference answers.

Read the report: [`ax/runs/2026-12-23/report.md`](ax/runs/2026-12-23/report.md)

Top tasks:

1. Say 'no API key needed' on the first screen agents read
2. Make the v1 shutdown unmissable in the old SDKs
3. Publish an AGENTS.md with the current package, client and API version

Draft fixes in [`ax/fixes/`](ax/fixes/): [`AGENTS.md`](ax/fixes/AGENTS.md), [`redirects.md`](ax/fixes/redirects.md), [`v1-shutdown-notices.md`](ax/fixes/v1-shutdown-notices.md).

One run per eval on one agent and model, so each result is a sample. See [the examples index](../README.md) for what each file is.
