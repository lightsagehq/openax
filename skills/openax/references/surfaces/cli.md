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

## Scoring

- Each command and flag it ran (`command` events) exists in the CLI's
  `--help` or reference. An invented flag fails.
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
keys; grade what was run, not the result.
