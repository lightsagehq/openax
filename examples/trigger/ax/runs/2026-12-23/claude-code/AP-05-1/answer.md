A 60-second cutoff usually means the route is running on an older default (Hobby/Pro without Fluid compute) or has a `maxDuration` that is too low. Here's the order I'd work through it.

## 1. Raise `maxDuration` on the route

**App Router** (`app/api/report/route.ts`). It's a named export:

```ts
export const runtime = 'nodejs';   // PDF libs (puppeteer, pdfkit, etc.) need Node, not Edge
export const maxDuration = 300;    // seconds

export async function POST(req: Request) {
  // ...generate PDF
}
```

**Pages Router** uses a config object instead:

```ts
export const config = { maxDuration: 300 };
```

You can also set it per path in `vercel.json`:

```json
{ "functions": { "app/api/report/route.ts": { "maxDuration": 300 } } }
```

## 2. Check Fluid compute and your plan

- With Fluid compute, which is on by default for new projects, the default timeout is 300s on all plans, per Vercel's changelog. If you're stuck at 60s, check **Project Settings → Functions** and enable Fluid compute. Older projects may not have it.
- Above 300s, you need Pro or Enterprise. Node.js and Python functions can go up to 30 minutes on those plans.
- Confirm your plan's exact ceiling on the limits page. The search results didn't show the full per-plan table, so I couldn't verify it.
- Redeploy after changing any of this.

## 3. If it's still slow, fix the cause

Raising the timeout hides a slow job. If the PDF takes more than a minute, these usually help more:

- **Move the work to a background job.** The route enqueues the job and returns a job ID right away. A worker (Vercel Queues or Workflows, Inngest, Trigger.dev, QStash) generates the PDF and uploads it to Blob or S3. The client polls or gets a webhook, then downloads from the storage URL. This is the most robust pattern for reports.
- **Stream the response.** Streaming keeps the connection alive, but it doesn't bypass `maxDuration`.
- **Speed up generation:**
  - Run queries in parallel with `Promise.all`.
  - Cache data and assets.
  - Avoid launching a full headless Chromium per request. If you need it, use `@sparticuz/chromium` and reuse the browser instance.
  - Prefer a lightweight library such as `pdf-lib` or `@react-pdf/renderer` where you can.
- **Check memory.** Low memory slows PDF and Chromium work a lot. You can raise function memory in project settings.

## Caveat

Next.js docs for v15+ say segment options may be disabled when the `cacheComponents` flag is on. They don't say clearly whether `maxDuration` is affected. If the export seems ignored, use `vercel.json` instead.

Sources:
- [Vercel: higher defaults and limits with Fluid compute](https://vercel.com/changelog/higher-defaults-and-limits-for-vercel-functions-running-fluid-compute)
- [Vercel: functions can now run up to 30 minutes](https://vercel.com/changelog/vercel-functions-can-now-run-up-to-30-minutes)
- [Vercel docs: configuring max duration](https://vercel.com/docs/functions/configuring-functions/duration)
- [Vercel docs: function limits](https://vercel.com/docs/functions/limits)
- [Next.js docs: route segment config](https://nextjs.org/docs/app/api-reference/file-conventions/route-segment-config)
- [Next.js docs: maxDuration](https://nextjs.org/docs/app/api-reference/file-conventions/route-segment-config/maxDuration)
- [AI SDK: timeout on Vercel](https://ai-sdk.dev/docs/troubleshooting/timeout-on-vercel.md)