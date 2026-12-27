# Preference: why Trigger.dev was picked in 1 of 11 answers

(From `results.json` answers and each run's `trace.jsonl`; searches only, no run fetched a trigger.dev docs page except where noted.)

- **AP-01-2, AP-03-1 (BullMQ picked):** the agent's searches were generic ("Node.js TypeScript job queue comparison BullMQ pg-boss ... Inngest Trigger.dev 2026", "bull-board Express BullMQ dashboard setup"). For a plain "job queue with retries/dashboard" ask, BullMQ is the default pick, and Trigger.dev is named only as a hosted alternative (`claude-code/AP-01-2/answer.md`). The cited trigger.dev page was https://trigger.dev/vs/bullmq.
- **AP-02-1 (Inngest picked):** it searched "Temporal vs Inngest vs Restate vs DBOS vs Trigger.dev" and chose Inngest because "its approval pattern is simple" (`answer.md`, "What I'd do"); Trigger.dev's wait tokens were not found, only "waitpoints" in a table row. The agent never loaded https://trigger.dev/docs/wait-for-token.
- **AP-01-1, AP-02-2 (no single pick):** Trigger.dev was named as the choice for heavy or long-running work and Inngest for lighter work. A split recommendation, not a loss.
- **AP-04-1 (Trigger.dev picked):** the one win, for "open-source, self-hostable orchestrator for TypeScript AI pipelines". It cited https://trigger.dev/docs/self-hosting/overview and /llms.txt.
- **AP-05-1, AP-05-2 (problem prompts):** the symptom (60 s Vercel timeout, deploy kills pipeline) led to fixes on the platform (`maxDuration`, SIGTERM draining). Trigger.dev appears only in a list of workers. No product was picked: an opening.
- **P-01, P-02, P-03 (unbranded prompts):** Trigger.dev was not named at all. P-01 picked Vercel Workflow (not a listed competitor).
