You have two options. Use **node-cron** with your own retry wrapper if you run a single process. Use **BullMQ** if you need retries that survive restarts, or if you run several instances.

## Option 1: node-cron with a retry wrapper

node-cron has no built-in retry, so wrap the job yourself.

```bash
npm i node-cron
npm i -D @types/node
```

```ts
import cron from "node-cron";

async function withRetry<T>(
  fn: () => Promise<T>,
  { retries = 5, baseMs = 1000, maxMs = 60_000 } = {}
): Promise<T> {
  for (let attempt = 0; ; attempt++) {
    try {
      return await fn();
    } catch (err) {
      if (attempt >= retries) throw err;
      const delay = Math.min(maxMs, baseMs * 2 ** attempt);
      const jittered = delay / 2 + Math.random() * (delay / 2);
      console.warn(`Attempt ${attempt + 1} failed, retrying in ${Math.round(jittered)}ms`, err);
      await new Promise((r) => setTimeout(r, jittered));
    }
  }
}

async function nightlyJob() {
  // your work here. Make it idempotent, because it may run more than once.
}

// every night at 02:00 in the given timezone
cron.schedule(
  "0 2 * * *",
  async () => {
    try {
      await withRetry(nightlyJob);
    } catch (err) {
      console.error("Nightly job failed after all retries", err); // alert here
    }
  },
  { timezone: "Europe/London" }
);
```

- **Catch errors in the callback.** The search results said node-cron doesn't catch rejected promises, so an uncaught throw can fail silently.
- **Retries are lost on restart.** If the process dies mid-retry, nothing resumes.
- **Multiple replicas each fire the job.** node-cron v4 has a `distributed` option with a Redis lock for this. I didn't check its exact API, so read the README first. Otherwise use Option 2.

## Option 2: BullMQ (persistent, retries, multi-instance safe)

This needs Redis.

```bash
npm i bullmq
```

```ts
import { Queue, Worker } from "bullmq";

const connection = { host: "127.0.0.1", port: 6379 };
const queue = new Queue("nightly", { connection });

// Idempotent, so it's safe to call on every deploy/startup.
await queue.upsertJobScheduler(
  "nightly-report",
  { pattern: "0 0 2 * * *", tz: "Europe/London" }, // BullMQ cron allows a seconds field
  {
    name: "run",
    opts: {
      attempts: 5,
      backoff: { type: "exponential", delay: 5000 },
      removeOnComplete: true,
      removeOnFail: 100,
    },
  }
);

new Worker(
  "nightly",
  async (job) => {
    await nightlyJob(); // throw to trigger a retry
  },
  { connection }
);
```

- Without `attempts`, a failed job is not retried.
- Without `backoff`, it is retried immediately.
- Each job is processed by one worker, so running several instances doesn't duplicate the run.
- The v6 docs say `repeat` is no longer valid in `Queue.add`. Use `upsertJobScheduler`.
- The search results didn't confirm how the scheduler's `attempts` and `backoff` apply to each cron-triggered run. Check the official docs and test with a deliberately failing job before relying on it.

## Tips
- Make the job **idempotent**, because retries and overlapping runs happen.
- Always set a **timezone**, or the job runs at server time.
- Send an **alert** when the final retry fails.
- If you deploy to a platform with its own scheduler (Kubernetes CronJob, cloud schedulers), that can replace in-app cron entirely.

Sources:
- [node-cron cookbook](https://www.nodecron.com/cookbook.html)
- [node-cron README (v4.6.0)](https://unpkg.com/node-cron@4.6.0/README.md)
- [LogRocket: task scheduling with node-cron](https://blog.logrocket.com/task-scheduling-or-cron-jobs-in-node-using-node-cron)
- [BullMQ job schedulers](https://docs.bullmq.io/guide/job-schedulers/)
- [BullMQ retrying failing jobs](https://docs.bullmq.io/guide/retrying-failing-jobs)
- [BullMQ v6 JobSchedulerJobOptions](https://docs.bullmq.io/api/interfaces/v6.JobSchedulerJobOptions.html)
- [Railway: Schedule, Retry, and Dead-Letter Jobs with BullMQ](https://railway.com/guides/bullmq-jobs-retry-dlq)