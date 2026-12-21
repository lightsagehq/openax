# Investigating a run

The question is: at which step did this run go wrong, and what in the docs
would have kept it on track?

## Read the trace in order

Open `ax/runs/<date>/<agent>/<id>/trace.jsonl` and walk it event by event.

| Event | Look for |
|---|---|
| `search` | Did the query name the product? Which results came back first? |
| `fetch` | Which pages did it read, and did any return an error or a 404? Was it the product's docs, a competitor's, or a third-party post? For Codex in Docker the trace can't show a failed page: check its answer. |
| `command` | Which packages did it install, at which versions? Did a command fail, and what did it try next? |
| `tool_call` | For MCP evals: which tools it called, with which arguments, and which calls failed. What a tool returned is in `raw.jsonl`. |
| `skill` | Which skills it loaded, and when. Codex has no such event: look for a `command` that reads `SKILL.md`. |
| `file_write` | Where the code it wrote first appears. Compare it with the criterion it failed. |
| `message` | What it told the user, including claims it didn't check. |

## Name the turning point

Pick the first event after which the run could no longer pass. Common ones:

- **Dead link:** it fetched a guessed or cited docs URL that 404'd, then
  fell back to an old page or memory. Fix: a redirect.
- **Blocked or empty page:** the docs page was blocked for its user agent or
  empty without JavaScript (check `ax/site-check.json`). Fix: allow the agent,
  or serve Markdown.
- **Memory over docs:** it wrote code without fetching any docs page, using
  an old package or method name. Fix: make the current name easy to find
  (llms.txt, AGENTS.md, a "migrate from" page that ranks for the old name).
- **Competitor's content:** a search answered with a competitor's comparison
  or tutorial. Fix: a page that answers that search for this product.
- **Missing step in the docs:** it followed the docs and the docs left out a
  step (an env var, an idempotency header). Fix: the docs page.

## Write it up

`ax/runs/<date>/investigations/<id>.md`:

1. **What failed:** the criterion or the pick, in one line.
2. **Turning point:** the event, quoted from the trace, with what came
   before and after it.
3. **Why:** the cause from the list above, or another one in plain words.
4. **Fix:** the page to change and the change, specific enough to become a
   task in step 7.

If the trace doesn't show why (the agent wrote correct code and a criterion
was wrong), say so, fix the criterion and regrade as "When a criterion is
wrong" in `grading.md` says, so the change is recorded.
