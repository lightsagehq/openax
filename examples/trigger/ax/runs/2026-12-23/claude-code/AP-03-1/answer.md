**Recommendation: BullMQ for the queue and Bull Board for the dashboard.** This is the standard setup for a Node/Express app. It needs Redis.

## Why this pairing
- **BullMQ** is Redis-backed. It supports retries with backoff, delayed and repeatable jobs, priorities, rate limiting, and parent/child flows.
- **Bull Board** (`@bull-board/api` plus `@bull-board/express`) mounts as Express middleware, for example at `/admin/queues`. It lets you view jobs, retry failed ones, and clean queues. Install the scoped packages, since the old unscoped `bull-board` is deprecated. The README says it supports BullMQ 5.56.0 and later, including all of v6.

## Minimal shape
```js
// queue.js
import { Queue, Worker } from 'bullmq';
const connection = { host: '127.0.0.1', port: 6379 };
export const emailQueue = new Queue('email', { connection });

// enqueue with retries
await emailQueue.add('send', payload, {
  attempts: 5,
  backoff: { type: 'exponential', delay: 2000 },
  removeOnComplete: 1000,
  removeOnFail: false,
});

// worker.js (run as a separate process)
new Worker('email', async job => { /* ... */ }, { connection, concurrency: 5 });

// app.js
import { createBullBoard } from '@bull-board/api';
import { BullMQAdapter } from '@bull-board/api/bullMQAdapter.js';
import { ExpressAdapter } from '@bull-board/express';
const serverAdapter = new ExpressAdapter().setBasePath('/admin/queues');
createBullBoard({ queues: [new BullMQAdapter(emailQueue)], serverAdapter });
app.use('/admin/queues', requireAdmin, serverAdapter.getRouter());
```
I wrote this from my own knowledge of the APIs. The search results only had fragments, so check the exact import paths against the Bull Board docs before you copy it.

## Practical notes
- **Protect the dashboard route.** Put auth middleware in front of it, because it can retry and delete jobs.
- **Run workers as a separate process** from the web server, so a slow job can't block requests.
- **Make jobs idempotent.** Retries mean a job can run more than once.
- **Set `removeOnComplete` and `removeOnFail`.** Otherwise Redis fills up with old jobs.

## Alternatives
- **pg-boss** is a good choice if you already have Postgres and don't want to run Redis. It has retries and is transactional with your DB, but it has fewer features and no dashboard as polished as Bull Board.
- **Agenda** (MongoDB) is aimed at scheduling. One source I found says its lock-based scheduling struggles with many concurrent workers, so I'd skip it for a new app.
- **Inngest or Trigger.dev** are hosted or durable-workflow options. They make sense if you want a managed dashboard and don't want to run infrastructure.

The comparison articles I found were mostly SEO-style blogs of uneven quality. Confirm maintenance status and versions on GitHub and npm before you commit.

Sources:
- [bullmq vs bee queue vs pg boss job queues nodejs 2026](https://www.pkgpulse.com/guides/bullmq-vs-bee-queue-vs-pg-boss-job-queues-nodejs-2026)
- [Node.js job queue libraries: BullMQ, Bee-Queue, pg-boss](https://www.pistack.xyz/posts/2026-07-24-nodejs-job-queue-libraries-bullmq-beequeue-pgboss/)
- [BullMQ alternatives (Encore)](https://encore.dev/articles/bullmq-alternatives)
- [Choosing the Right Node.js Job Queue (Judoscale)](https://judoscale.com/blog/node-task-queues)
- [bull-board README](https://raw.githubusercontent.com/felixmosh/bull-board/HEAD/README.md)
- [Bull Board: Your first dashboard](https://felixmosh.github.io/bull-board/guide/your-first-dashboard)
- [Bull Board: Express server adapter](https://felixmosh.github.io/bull-board/server-adapters/express)
- [How to Monitor BullMQ with Bull Board (OneUptime)](https://oneuptime.com/blog/post/2026-01-21-bullmq-bull-board/markdown)