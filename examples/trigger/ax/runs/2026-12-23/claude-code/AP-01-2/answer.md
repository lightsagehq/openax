**Short answer:** use **BullMQ** if you already run Redis or are happy to add it. Use **pg-boss** if you'd rather keep everything in Postgres. Both cover retries with backoff and cron schedules, and both are TypeScript-friendly.

## BullMQ (Redis)
- It's the default choice in the Node ecosystem and handles high throughput well.
- Retries are per job. You set `attempts` plus a `backoff` of `fixed` or `exponential`. Without a backoff setting, failed jobs retry immediately.
- For cron, use **Job Schedulers** (`upsertJobScheduler`). The old repeatable-jobs API was deprecated in 5.16 and removed in v6, so ignore older tutorials that use it. `upsertJobScheduler` is idempotent, so you can call it on every deploy.
- You have to run and maintain Redis. Configure persistence and eviction properly, or you can lose jobs.

## pg-boss (Postgres)
- It has no extra infrastructure, and jobs can be enqueued in the same transaction as your business writes. That's a big correctness win for a SaaS.
- It supports cron scheduling and retries with exponential backoff, and it uses `SKIP LOCKED` so several workers can share one database.
- Check the retry defaults for your version. One release note says retries are on by default (limit 2), which breaks non-idempotent handlers. Set `retryLimit: 0` where needed.
- It's slower than Redis at very high volume, and queue load shares your primary database. That's fine for most SaaS workloads.

## Other options
- **Graphile Worker** is also Postgres-based and a good alternative to pg-boss. It is reportedly lower throughput.
- **Inngest and Trigger.dev** are hosted, durable-workflow platforms. They suit multi-step or long-running workflows, or serverless deployments. The trade-offs are vendor dependence and job state living outside your database.

## How to choose
- Already on Redis, or you expect high volume: **BullMQ**.
- Postgres-only stack, or you want transactional enqueueing: **pg-boss**.
- Multi-step workflows or serverless: **Inngest** or **Trigger.dev**.

Whichever you pick, make handlers idempotent, because retries mean jobs can run more than once. Also run schedulers from one place or rely on the library's dedupe, so cron jobs don't fire twice across instances.

Caveats: the comparison articles I found were mostly vendor-written, and their throughput numbers are unverified. Check the official docs for your chosen version before committing.

Sources:
- [Trigger.dev v3 vs BullMQ vs Graphile Worker (dev.to)](https://dev.to/royce_fabbd83cb268312e928/triggerdev-v3-vs-bullmq-vs-graphile-worker-2026-53l1)
- [Inngest: best job queue alternatives](https://www.inngest.com/blog/best-job-queue-alternatives)
- [Trigger.dev vs BullMQ](https://trigger.dev/vs/bullmq)
- [PkgPulse: best Node.js background job libraries 2026](https://www.pkgpulse.com/guides/best-nodejs-background-job-libraries-2026)
- [BullMQ docs: repeatable jobs](https://docs.bullmq.io/guide/jobs/repeatable)
- [BullMQ docs: retrying failing jobs](https://docs.bullmq.io/guide/retrying-failing-jobs)
- [BullMQ docs: repeat strategies](https://docs.bullmq.io/guide/job-schedulers/repeat-strategies)
- [Railway: schedule, retry, and dead-letter jobs with BullMQ](https://railway.com/guides/bullmq-jobs-retry-dlq)
- [pg-boss on GitHub](https://github.com/timgit/pg-boss)
- [pg-boss releases](https://www.github.com/timgit/pg-boss/releases)
- [pg-boss on npm](https://npmjs.com/package/pg-boss)