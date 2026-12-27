There isn't one tool for this. Several TypeScript options do it, and they all work the same way. The agent's state is saved to durable storage, the process exits, and a later human action resumes it. Waiting costs nothing, so days are fine.

**Options, by fit**

- **Vercel Workflow DevKit with `WorkflowAgent`, built on the AI SDK.** This is the closest match if you're already using the AI SDK. A tool marked `needsApproval` pauses the agent. Because the workflow is durable, the user can approve hours or days later and the agent picks up where it stopped. Hooks and webhooks also let you email or Slack an approval link that resumes the run.
- **Cloudflare Agents SDK.** It has a `waitForApproval()` helper, and the docs say approval gates can wait hours, days, or weeks. You can set a timeout. If it expires, the workflow continues without approval data, so you have to handle that case yourself.
- **LangGraph.js.** You call `interrupt()` inside a node. State is saved through a checkpointer, and you resume with `new Command({ resume: value })` on the same `thread_id`. Use a durable checkpointer such as Postgres, because without one you can't resume. The resume value becomes the return value of `interrupt()`.
- **Inngest.** `step.waitForEvent()` pauses until an approval event arrives, with no compute cost while it waits. You can set a timeout.
- **Restate.** Durable execution lets the agent wait for an external signal and resume exactly where it left off, even if the process restarts.
- **Temporal.** Not covered by my searches. From general knowledge, Temporal's TypeScript SDK handles this with signals, but I didn't verify that here.

**How to choose**

- If you're on Next.js and Vercel with the AI SDK, use Workflow DevKit.
- If you're on Cloudflare, use the Agents SDK.
- If your agent is already a LangGraph graph, add `interrupt()` and a Postgres checkpointer.
- If you want a general-purpose durable backend, use Inngest, Restate, or Temporal.

Whichever you choose, plan for the approval never arriving. Add a timeout, an escalation, or a default action. Also keep the paused state serializable. Anything you can't serialize is lost on resume.

I didn't check version stability or pricing for any of these, and several of the docs are recent. Check the current docs before committing.

Sources:
- [Human-in-the-loop with LangGraph.js (DEV)](https://dev.to/gabrielanhaia/human-in-the-loop-with-langgraphjs-pausing-a-graph-for-approval-2eee)
- [Workflow DevKit: human in the loop](https://app.unpkg.com/workflow@5.5.0/files/docs/cookbook/agent-patterns/human-in-the-loop.mdx)
- [What is WorkflowAgent (Vercel)](https://vercel.com/kb/guide/what-is-workflowagent)
- [Cloudflare Agents: human in the loop](https://developers.cloudflare.com/agents/concepts/agentic-patterns/human-in-the-loop/)
- [Cloudflare Agents: HITL patterns guide](https://developers.cloudflare.com/agents/guides/human-in-the-loop)
- [Restate: human in the loop](https://docs.restate.dev/ai/patterns/human-in-the-loop.md)
- [Inngest: human in the loop](https://www.inngest.com/docs/ai-patterns/human-in-the-loop)
- [AI SDK cookbook: durable agent](https://ai-sdk.dev/cookbook/guides/durable-agent-dts)
- [LangGraph.js interrupts](https://docs.langchain.com/oss/javascript/langgraph/interrupts)
- [LangGraph.js checkpointers](https://docs.langchain.com/oss/javascript/langgraph/checkpointers.md)