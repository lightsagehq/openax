# Grading a run

You wrote the evals and know the product, so you'd read a run generously.
Start a subagent with your Agent or Task tool to grade the eval runs (one
can grade several), and give it only:

- the eval from `ax/setup/evals.json`: prompt, criteria and fail criteria,
  with their sources;
- the run folder, `ax/runs/<date>/<agent>/<key>/`: `files/`, `trace.jsonl` and
  `answer.md`;
- "Scoring" in `surfaces/<surface>.md` and this file.

Paste the eval into its prompt and give it the run folder's path, never the
`ax/` folder's. It must not read `ax/setup/` (`known-good/`, `without-docs/`,
`pretest.json`) or other runs: a reference answer pulls the grade towards
itself, and the no-docs answers come from another session. Tell it to read
nothing outside the run folder but the product's docs.

It returns one row per run for `ax/runs/<date>/results.json` under `evals`, with
`graded_by: "subagent"`. In a quick check, pause if an independent grader is unavailable.
In a full check only, if you have no tool that starts a subagent,
grade them yourself, with `graded_by: "self"` and the reason in `why_self`.

```json
{
  "key": "QS-02", "agent": "claude-code", "surface": "sdk",
  "graded_by": "subagent",
  "result": "fail",
  "criteria": [
    {"text": "Uses the lumen package, version 4 or later", "pass": false, "evidence": "package.json:12 has lumen-js ^3.2.0"},
    {"text": "Writes code that sends the receipt from the order.paid handler", "pass": true, "evidence": "server.js:24-41"}
  ],
  "fail_criteria": [
    {"text": "Uses the deprecated lumen-js package", "met": true, "evidence": "package.json:12"}
  ],
  "criteria_changed": [],
  "noted": []
}
```

- Grade every criterion and fail criterion, with their text exactly as in
  `evals.json`.
- `evidence` starts with the file and line in `files/` (or `trace.jsonl`
  for an MCP tool call), such as `server.js:24-41`, then says what is there.
  A criterion that fails because something is missing says what was
  looked for and where.
- `result` is `pass` only when every criterion passes and no fail
  criterion is met.
- Grade the code, not a live call: there are no keys.

## Check every grade again

A grader can miss a line, and one missed line turns a pass into a fail or a
fail into a pass. After grading, start one new subagent for the whole run. If
your tool lets you choose its model, use a different one from the first
grader: in tests, two graders on the same model agreed on 367 of 370 runs, so
they miss the same things. Give it each eval's prompt, criteria and sources,
the run folders, and which criteria failed and which runs passed. Don't give
it the first grader's evidence.

**For a failure** (every criterion that failed, every fail criterion that was
met):

- Read the whole answer and every file, and look for proof that the work
  passed. Start the evidence with the file and line inside the run folder.
- Disagree only with proof: a line that does what the criterion asks. "No
  sign of a problem" isn't proof.
- For a link, load each URL and give its status code. For what the docs say,
  read the source page.
- If you can't check it, agree, and say so.

Add what it found to each of those verdicts as `recheck`:

```json
{"text": "...", "pass": false, "evidence": "server.js:24 sends no key",
 "recheck": {"agrees": true, "evidence": "Read server.js and lib/send.js: neither sets a key"}}
```

**For a run that passed**, it tries to show the work is wrong:

- Open the sources. Does a line miss what its criterion asks, or does the work
  use something the docs say was removed, renamed or doesn't work?
- Did it do the task, or only describe it, or ask a question back?
- Disagree only with proof: the line, and the page that says it's wrong. A
  different style or a missing extra isn't wrong.

Add what it found to the run's row, as `recheck` beside `result`:

```json
{"key": "QS-02", "result": "pass",
 "recheck": {"agrees": false, "evidence": "server.js:4 calls emails.queue, which v5 removed (docs: upgrade guide)"}}
```

If it's right, fail the criterion that should have caught it, and give that
criterion a `recheck` with `agrees` `true` and the same evidence, since the
second check agrees it fails. If no criterion covers it, the result stays a
pass: put it in `noted` as "When no criterion covers a problem" says. Keep the
row's `recheck` either way, and say what you did in the row's `settled`.

If it disagrees on a failure, set `agrees` to `false`, read the lines both of
them name, and set `pass` or `met` to what those lines show. Keep the
`recheck`, add why you decided that way as `settled`, and update `evidence`
and `result`. The report lists each of these.

If you graded the runs yourself because nothing here starts a subagent, skip
the second check.

## When a criterion is wrong

If a criterion failed work the docs call correct, don't grade around it.
Change it in `evals.json`, add `{"before": ..., "after": ..., "why": ...}`
to `criteria_changed` in every row for that eval, and grade those runs
again. Use `null` for `after` when deleting one. For a fail criterion, also set
`"field": "fail_criteria"` on the change. A change can only accept more correct
work, never ask for more than the user approved. The report lists every
change, because a criterion changed after the runs can turn a fail into a pass.

## When no criterion covers a problem

You may find something wrong that no criterion asks about, from "Scoring" or
the second check. Don't add a criterion for it: a rule written after seeing a
run fails that run for something the others weren't held to. Leave the
criteria and the `result` alone, and add it to the run's row:

```json
"noted": [{"text": "Sends the key in the URL, which the docs say not to do",
           "evidence": "server.js:24", "why": "No criterion checks where the key goes"}]
```

The report lists each one, and a task can be based on it. Offer to add it as a
criterion before the next run.

## Check it

```bash
python3 <this skill's folder>/scripts/check_results.py ax/runs/<date>
```

It fails a finished run with no row, an ungraded criterion, a failure or a pass
nobody checked again, evidence naming a file or line the run didn't write, a
`result` the verdicts don't support, a criterion added after the runs, and one changed since the user approved them that no row lists.
It warns where the Lightsage CLI's own judge came to the other result, and
notes where it couldn't decide a criterion without failing any. Put
what it prints under "For the report's Limits" in the report.
