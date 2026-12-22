# Surface: skills

Does an agent load the product's skill when it should, and follow its steps?

## Read first

Each published `SKILL.md`: its description (what makes an agent load it) and
its steps.

In the repo's commits, look for skills and steps added this year; in the
product's issues, for the jobs its skills claim to do.

## Writing the prompt

A request the skill's description should match, in the user's words, without
the skill's name: "Set up error tracking in a new Express app with Lumen."

## Start

The skill installed in the run's folder: add a `setup_commands` entry that
installs it, such as `npx --yes skills add <owner>/<repo> --yes`. The last
`--yes` matters: without it the installer asks which skills to install, and
nobody is there to answer.

Pi skips a folder's skills unless it's told to trust the folder.
`run_agent.py` and the Lightsage CLI (from 0.14.1) do that. On an older CLI,
Pi in Docker never sees the skill: ask the user to update the CLI, or run Pi
with `"runners": {"pi": "local"}` in `brand.json`.

## Evaluation criteria

From the trace: the agent read the skill's `SKILL.md`, ran the steps it
gives in order, and produced what the skill says it produces.

## Scoring

- The trace shows it loaded the skill: a `skill` event with its name and no
  error, or, for Codex, a `command` that reads its `SKILL.md`. A run that
  never loaded the skill fails, however good the output.
- It ran the skill's steps in order and produced what the skill promises.

## Turning points

- The request didn't match the skill's description, so it never loaded.
- It loaded the skill but skipped a step the skill didn't mark as required.

## Fixes

A description that names the requests users actually type, and steps that
say what is required and what each one produces.

## Runner extras

The skill's install command in `start.setup_commands`.
