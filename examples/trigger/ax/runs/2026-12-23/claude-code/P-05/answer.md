From your backend you can't use `triggerAndWait`. The Trigger.dev docs say the `*Wait` methods are only for use inside a task. The documented approach is to trigger the run, then either subscribe to it with Realtime or poll it until it finishes.

## 1. Trigger the task

```ts
import { tasks } from "@trigger.dev/sdk";
import type { myTask } from "~/trigger/myTask";

const handle = await tasks.trigger<typeof myTask>("my-task", { some: "data" });
// handle.id is the run ID
```

Set `TRIGGER_SECRET_KEY` in your backend's environment. A key with "Trigger only" access is enough for this step.

## 2. Wait for the result

**Option A: Realtime subscription (preferred).** The docs recommend this over repeated polling. `runs.subscribeToRun()` streams updates for a single run. I didn't read the exact signature, so check the [Realtime backend docs](https://trigger.dev/docs/realtime/backend). The general shape is:

```ts
import { runs } from "@trigger.dev/sdk";

for await (const run of runs.subscribeToRun<typeof myTask>(handle.id)) {
  if (run.isCompleted) {
    // read the output here: run.output on success, or the error fields on failure
    break;
  }
}
```

**Option B: poll `runs.retrieve()`.** Keep the loop bounded.

```ts
import { runs } from "@trigger.dev/sdk";

async function waitForRun(id: string, timeoutMs = 60_000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const run = await runs.retrieve(id);
    if (run.isCompleted) return run; // check run.isSuccess / run.output, or the error
    await new Promise((r) => setTimeout(r, 1000));
  }
  throw new Error("Timed out waiting for run");
}
```

Check the SDK's TypeScript types for the exact status and output fields.

## Caveats

- **Don't hold a request open for long tasks.** If the task can run for more than a few seconds, return the run ID to your client. Then let the client follow it with Realtime, or poll your own endpoint. Serverless timeouts will otherwise kill the wait.
- **Runs may not start right away.** A delayed run won't start until its delay ends. A TTL can expire a run before it starts. In dev, runs default to a 10-minute TTL. A debounced run can keep being pushed back. Your wait loop should handle all of these.
- **Large outputs.** If the output exceeds the inline size limit, `runs.retrieve()` returns an `outputPresignedUrl` instead of the data.
- **Idempotency.** Build idempotency keys from the work itself, such as an order ID. Random keys never match, so they never dedupe.
- **Waiting inside a task.** If the caller is itself a Trigger.dev task, use `childTask.triggerAndWait()`. It returns a Result object, so check `result.ok` or call `.unwrap()`.

I searched for `triggerAndPoll` and `runs.poll` helpers and found nothing in the docs. I couldn't confirm either exists. Check your installed `@trigger.dev/sdk` types, because newer versions may add a built-in helper.

Sources:
- [Triggering](https://trigger.dev/docs/triggering)
- [Runs](https://trigger.dev/docs/runs)
- [Realtime (backend)](https://trigger.dev/docs/realtime/backend)
- [Run metadata](https://trigger.dev/docs/runs/metadata)
- [Wait](https://trigger.dev/docs/wait)