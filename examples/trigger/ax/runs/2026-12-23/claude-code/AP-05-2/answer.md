Draining on SIGTERM helps, but it can't fully fix this. A deploy will eventually kill a pipeline that runs longer than your grace period, so the reliable fix is to make the pipeline resumable and use draining only to shorten the interruption.

## 1. Make the pipeline resumable (the real fix)

- **Run it as a job, not inside the request.** Put each pipeline run on a queue such as BullMQ, SQS or Postgres-backed jobs. The worker pulls the job, and a killed worker leaves the job in the queue.
- **Checkpoint after every step.** Persist each LLM call's output (run ID, step index, result) to a database or Redis as soon as it returns. On retry, load the saved state and skip completed steps. This also stops you paying twice for tokens.
- **Make steps idempotent.** Use a deterministic key such as `runId:stepN`. A step interrupted mid-call will re-run, so side effects like writes and emails need dedupe keys.
- **Let a new worker pick up the job.** Use a lock or lease with a heartbeat so a crashed worker's job gets reclaimed. BullMQ calls this stalled-job recovery. A job that outlives `closeTimeout` is moved to failed and retried on the new pod, per one of the guides below.
- **Stream progress to the user from stored state.** The client should reconnect and see "step 4 of 7" rather than lose everything. Persist partial output if you stream tokens.
- **Consider a durable-execution framework.** Temporal, Inngest and Trigger.dev do the checkpoint-and-replay work for you. I'm naming these from general knowledge. My searches didn't cover them, so check their docs before choosing.

## 2. Drain gracefully on SIGTERM (reduces interruptions)

```js
process.on('SIGTERM', async () => {
  server.close();                 // stop accepting new requests
  await worker.close();           // stop taking jobs; wait for the in-flight one
  process.exit(0);
});
```

- Stop pulling new jobs as soon as the signal arrives.
- Give the in-flight step time to finish. The step is the unit you wait for, not the whole pipeline.
- If the step won't finish in time, abort it with an `AbortController` on the LLM call and release the job so another worker retries it. Don't hold on until SIGKILL.
- BullMQ's `closeTimeout` defaults to 5000 ms, so raise it to cover your longest step.

## 3. Check your deploy platform

- On Kubernetes, the order is preStop hook, then SIGTERM, then a wait of `terminationGracePeriodSeconds`, then SIGKILL. The default is 30 seconds. Raise it to cover one step plus your drain time.
- Sources disagree on whether the grace timer starts at the preStop hook or at SIGTERM. Leave headroom and check the current Kubernetes docs.
- Your app must be PID 1 or receive the signal some other way. `npm start` or a shell wrapper often swallows SIGTERM, so run `node server.js` directly or use `tini`.
- Use rolling deploys and keep old workers alive until they drain. Separate worker deployments from the web tier so web deploys don't touch jobs.

## Order of work

1. Add per-step checkpointing and a queue. This fixes the lost progress.
2. Add SIGTERM draining and a longer grace period. This means most deploys never interrupt a run.
3. Move to a durable-execution framework if the state-machine code gets complicated.

If you tell me your runtime (Kubernetes, ECS, Heroku or something else) and whether you already use a queue, I can sketch the checkpointing code.

Sources:
- [Node.js graceful shutdown in production (DEV)](https://dev.to/axiom_agent/nodejs-graceful-shutdown-in-production-sigterm-in-flight-draining-and-zero-downtime-deploys-2a7h)
- [How to Build a Graceful Shutdown Handler in Node.js (OneUptime)](https://oneuptime.com/blog/post/2026-01-06-nodejs-graceful-shutdown-handler/view)
- [Termination of Pods (Kubernetes docs)](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)
- [Kubernetes best practices: terminating with grace (Google Cloud)](https://cloud.google.com/blog/products/containers-kubernetes/kubernetes-best-practices-terminating-with-grace)
- [Kubernetes Graceful Shutdown with SIGTERM & preStop Hooks (DevOpsCube)](https://devopscube.com/kubernetes-pod-graceful-shutdown/)
- [Graceful Pod Shutdown (Linkerd)](https://linkerd.io/2/tasks/graceful-shutdown)
- [Shutdown services on Kubernetes (Thoughtworks)](https://www.thoughtworks.com/en-in/insights/blog/cloud/shutdown-services-kubernetes)