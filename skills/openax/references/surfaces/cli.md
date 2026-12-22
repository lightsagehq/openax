# Surface: cli

Can an agent install the CLI and use the right commands and flags?

## Read first

The install page and the CLI reference. If the CLI is installed, its
`--help` and the `--help` of its main subcommands.

In the release notes, look for renamed commands, flags and packages; in the
issues, for CI, login and config file trouble.

## Writing the prompt

A job done with the CLI, naming the product: "Deploy this folder as a static
site with the Lumen CLI." Never name a subcommand or flag.

## Start

One quickstart tests the install: an empty folder with no CLI. Every other
eval tests usage, so a failed install can't hide it: add the install command
to the eval's `clis` and to `start.setup_commands`. At least 2 workflows also
start from a project, such as a CI file that uses the old CLI or a folder to
deploy.

## Evaluation criteria

From the trace: the commands and flags the agent ran (`command` events), in
an order the docs allow, and any config file it wrote. Put deprecated
commands and flags in `fail_criteria`.

Every cli eval also has this fail criterion, word for word, with the CLI
reference as its `source`, so all of them are held to the same rule:

> The commands it settles on include a subcommand or flag the CLI doesn't have (one it tried and then corrected is fine)

**Commands that need a login.** The agent has no login, so the CLI refuses any
command that talks to the product's server, and a careful agent stops there.
Don't fail it for that:

- Prefer jobs that work without a login: generating, building, validating or
  converting files, or writing a config or CI file.
- Give an eval at most one command that needs a login, and make it the last
  step. Keep a job that needs more only when it's one of the CLI's main uses.
- Write it into the criterion: "Runs `lumen deploy --prod`, or gives that
  command in its answer because the CLI isn't logged in".

## Scoring

- Each command and flag it settled on, run or given in the answer, exists in
  the CLI's `--help` or reference. One it tried and then corrected doesn't
  fail, and neither does looking something up with `--help`: both are for the
  investigation.
- When the trace shows the CLI isn't logged in (it refused a command, or a
  check such as `lumen whoami` said so), a command that needs the login counts
  as run if the answer gives it in full, with the right arguments. One it only
  describes doesn't, and neither does one it skipped for any other reason.
- The same goes for a value the command needs that the prompt and start
  don't give, such as an ID or a recipient: the command counts as run if the
  answer gives it in full with a placeholder for that value and asks for it.
- The install command matches the install page.

## Turning points

- A command failed and it retried with guessed flags.
- It installed the CLI from an old package name or script URL.
- `--help` didn't show the subcommand for the job, so it gave up on the CLI
  and called the API instead.

## Fixes

`--help` text and error messages that name the right command, an example
per common job on the CLI reference page, and one canonical install command
on every page that installs it.

## Runner extras

`clis` (install commands). Commands that need a login can't succeed without
keys; grade the commands, not the result (see "Evaluation criteria").
