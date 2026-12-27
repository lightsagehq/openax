**My pick: Trigger.dev (v4). If you have a platform team and need heavy-duty guarantees, use Temporal instead.**

**Why Trigger.dev fits TypeScript AI pipelines**
- It's TypeScript-first. Tasks are plain code in your repo.
- Tasks have no timeout, which suits long LLM, agent, and media jobs.
- It's described as Apache 2.0 and self-hostable with Docker Compose or Kubernetes. The same codebase runs on Cloud and self-hosted.

**The alternatives**
- **Temporal:** This is the strongest on durability and scale. It's multi-language and uses replay-based durable execution. The cost is operational: you run a stateful cluster plus workers, and workflows have to be deterministic. I'd pick it for large systems with an ops team.
- **Hatchet:** It runs on Postgres, which is simpler to operate than Temporal. It's described as Temporal-style with low latency. Choose it if you want that model with less infrastructure.
- **Inngest:** It has a good event-driven developer experience. Its self-hosting and licensing story is unclear. One source says only the dev server is open source and self-hosting is an enterprise feature. Another says Apache 2.0 with a delayed conversion, and Inngest's own post mentions an earlier SSPL license. Check its LICENSE file before committing.
- **n8n and Activepieces:** They're workflow builders, not code-first orchestrators. n8n is fair-code, not OSI open source.

**Caveats**
- My sources were mostly comparison blogs and aggregators, not primary documentation. One of them claims some Trigger.dev v3 components are AGPL, which I couldn't confirm. Read each repo's LICENSE and self-hosting docs before you decide.
- Self-hosted Trigger.dev can lag the cloud on features, so check the self-hosting docs for current limitations.
- A short spike is worth it. Build one real pipeline, with retries, a long LLM call, and a fan-out step, in your top two candidates.

Sources:
- [Trigger.dev llms.txt](https://trigger.dev/llms.txt)
- [Trigger.dev self-hosting overview](https://trigger.dev/docs/self-hosting/overview)
- [Trigger.dev vs Inngest 2026 (Automation Atlas)](https://automationatlas.io/guides/trigger-dev-vs-inngest-2026-comparison/)
- [Inngest 1.0 self-hosting announcement](https://inngest.com/blog/inngest-1-0-announcing-self-hosting-support)
- [Workflow engine comparison gist](https://gist.github.com/yigitkonur/6e023728705f137e3ff74e5b092e0bf5)
- [Open Source Workflow Engines (MIT or Apache)](https://agentic-ai.readthedocs.io/en/latest/WorkflowBuilders/open-source/)
- [Inngest vs Trigger.dev (promptstoproduct)](https://www.promptstoproduct.com/inngest-vs-trigger-dev)
- [n8n alternatives](https://blog.n8n.io/n8n-alternatives/)