Which option fits depends on how long the job runs and whether it must survive failures.

## Pick by job type

| Need | Use |
|---|---|
| Small work after responding (emails, logging, cache warming) that fits within the function's limit | `after()` (Next.js) or `waitUntil` |
| Retries, fan-out, or events, where a dropped job isn't acceptable | **Vercel Queues** |
| Multi-step or long jobs that need durability, sleeps, or waiting on external events | **Vercel Workflow** (Workflow SDK, open source) |
| A schedule | **Cron Jobs** that trigger one of the above |
| Jobs that run for hours, or need a persistent process | A separate worker (container or VM), or a third-party durable-execution service such as Inngest or Upstash Workflow |

## Details

- **`after()` and `waitUntil` don't extend the timeout.** The work still shares the function's `maxDuration`. They only let it continue after the response is sent.
- **Raising `maxDuration` is a stopgap.** With Fluid compute, Hobby gets 300s. Pro and Enterprise default to 300s with a max of 800s. A beta tier goes up to 1800s (30 min) on Pro and Enterprise. It needs Fluid compute, and only certain runtimes are supported. Set it per route:
  ```ts
  export const maxDuration = 800; // seconds
  ```
  Use this for one-off long requests. It isn't a good base for background jobs, because a single invocation has no retries and no resume if it dies.
- **For real long jobs, split the work.** Workflow and Queues break it into steps or messages. Each step stays under the limit, and failed steps are retried and can resume. Your Next.js route only enqueues or starts the job and returns a job ID. The client then polls or subscribes for status.
- **My default:** start with Workflow for anything multi-step or longer than a minute or two. Use Queues for simple retryable tasks. Use `after()` for quick fire-and-forget work.

I didn't verify the 30-minute beta details beyond the docs and changelog. Check the limits page before depending on them. Also confirm that Queues and Workflow are available on your plan and what they cost. The Inngest and Upstash pages are vendor content, so weigh their comparisons with that in mind.

Sources:
- [Background workers on Vercel (KB)](https://vercel.com/kb/guide/background-workers-on-vercel)
- [Vercel docs: Background workers](https://vercel.com/docs/background-workers)
- [How to run background jobs in Next.js on Vercel](https://vercel.com/kb/guide/how-to-run-background-jobs-in-nextjs-on-vercel)
- [Next.js docs: Background jobs guide](https://nextjs.org/docs/app/guides/background-jobs)
- [Vercel Functions can now run up to 30 minutes](https://vercel.com/changelog/vercel-functions-can-now-run-up-to-30-minutes)
- [Higher defaults and limits with Fluid compute](https://vercel.com/changelog/higher-defaults-and-limits-for-vercel-functions-running-fluid-compute)
- [Vercel docs: Fluid compute](https://vercel.com/docs/fluid-compute)
- [Vercel docs: Configuring maximum duration](https://vercel.com/docs/functions/configuring-functions/duration)
- [Vercel docs: Function limits](https://vercel.com/docs/functions/limits)
- [DEV Community: Background jobs on Vercel in 2026](https://dev.to/ahmed_mahmoud360/background-jobs-on-vercel-in-2026-field-notes-on-waituntil-queues-workflow-and-cron-1l6g)
- [Inngest: Vercel long-running background functions](https://www.inngest.com/blog/vercel-long-running-background-functions)
- [Upstash: Vercel cost and workflow](https://upstash.com/blog/vercel-cost-workflow)