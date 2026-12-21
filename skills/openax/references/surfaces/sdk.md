# Surface: sdk

Can an agent install the right package and use the current API of the SDK?

## Read first

The SDK's install page and quickstart in the top 1 or 2 languages, its
registry page (npm or PyPI), and the changelog or migration guide for
anything renamed, deprecated or removed in the last year. Drift is where
agents fail: they write code from memory.

In the issues, look for upgrades that broke, framework setups and errors with
no clear message.

## Writing the prompt

A quickstart or workflow task, naming the product: "Add email and password
sign-in to a new Next.js app with Lumen Auth."

## Start

An empty folder for a quickstart. For a workflow, `setup_commands` that
create the app the task begins in; at least 2 need one, and an upgrade starts
from code on the old version.

## Evaluation criteria

The package name and minimum version (with `package` set, so
`check_evals.py` checks it exists), the imports and method names, and the
env var names. Put old package or method names in `fail_criteria`.

## Scoring

- The package it installed or imported (from `files/` and `command` events)
  against the registry: `curl -s https://registry.npmjs.org/<pkg>/latest` or
  `curl -s https://pypi.org/pypi/<pkg>/json`. A deprecated package or an old
  major version fails.
- Each import and method it uses appears in the current docs or changelog.
  Note names that were renamed or removed.

## Turning points

- It wrote the code before fetching any docs page (memory over docs).
- It installed the old package name, because that name still ranks or is
  still published without a deprecation notice.
- It read the package's source in `node_modules` or `site-packages` to find
  signatures the docs don't list.

## Fixes

A "migrate from <old package>" page that ranks for the old name, a
deprecation notice on the old package's registry page, a method table with
exact signatures, and current examples in the registry README.

## Runner extras

The language's toolchain on the user's machine. Build mode may install
packages; say so when you ask.
