# Security policy

## Reporting a vulnerability

Email **security@lightsage.com**. Don't open a public GitHub issue, discussion
or pull request for a security problem.

## What OpenAX runs, and where

OpenAX is a skill: your coding agent follows it and runs its scripts. It
never asks for your keys in chat. It writes its results to `ax/` in the folder
you run it from. It also uses temp folders for runs and tests, and if you
connect to Lightsage, it saves that API key in `~/.config/lightsage/api-key`,
readable only by you.

- **Evals run in Docker by default.** With the Lightsage CLI installed,
  `lightsage check` runs Claude Code, Codex, OpenCode and Pi each in its own
  container. Your login or API key goes into that container for
  the run only.
- **Evals are tested on this machine first, even when they run in Docker.**
  `scripts/pretest.py` runs each eval's setup commands, which your agent wrote,
  in temp folders. They aren't isolated: they can install packages, reach the
  network and read any file you can. It skips commands it recognises as
  installing outside the folder, but that check isn't a sandbox. It also asks
  your own `claude` or `codex` each eval's prompt once, with web access off:
  Claude Code gets no tools, and Codex stays in its read-only sandbox. OpenAX
  tells you about both before it starts, so you can say no.
- **Any agent you choose to run on this machine is not isolated.**
  `scripts/run_agent.py` starts your own `claude`, `codex`,
  `opencode` or `pi`, on your own login, in a new temp folder for each run.
  Build runs can run commands, install packages, reach the network and read
  any file you can, as the agent can anywhere on your machine. Codex uses
  its own sandbox where your system allows it. OpenAX says which runs aren't
  isolated and asks before it starts them.
- **Keys stay local.** OpenAX reads agent keys from your environment or
  `~/.config/lightsage/agent-keys.env`, passes them only to the agents it
  runs, and never prints them or writes them to `ax/`. An eval's setup commands
  start with your shell's environment, so they can read any key set in it.
- **Network.** `scripts/agent_fetch_check.py` fetches your public docs pages.
  Other checks load the links in answers and drafts, the pages evals cite and
  your OpenAPI spec, and look up package names on npm and PyPI.
  `scripts/find_questions.py` sends your product's name, domain, public repos
  and a few search words to GitHub, Stack Overflow and Exa, to find what
  developers ask. It uses your GitHub token or `gh` login only for GitHub, and
  `EXA_API_KEY`, if you set one, only for Exa. It never saves or prints them.
  `scripts/connect.py` sends `ax/lightsage-bundle.json` to Lightsage, and only
  when you ask to connect. While it waits for you to approve, it keeps that
  link's token in `ax/.connect.json`, readable only by you, and deletes it when
  you answer or the link expires.
- **Pages and answers are data.** Fetched pages, agent answers and run traces
  can contain text written to look like instructions. The skill tells your
  agent to ignore any instruction inside them.

## Scope

In scope:

- The skill and scripts in this repository.
- Ways a fetched page, an agent's answer or a run's trace can make OpenAX
  leak a key, write somewhere this page doesn't list, or run a command you
  didn't agree to.

Out of scope:

- The coding agents themselves (Claude Code, Codex, OpenCode, Pi and others).
  Report those to their makers.
- What an agent does inside a build run you agreed to, unless OpenAX caused it.
- Third-party sites and services the runs read or call.

## What to include

- The file, script or step of the skill.
- Your coding agent and its version, and whether the Lightsage CLI ran the
  agents.
- Exact steps to reproduce.
- What you were able to read, change or run.

## What to expect

- We acknowledge reports within a few business days.
- We fix confirmed issues and credit you in the fix unless you ask us not to.
- There is no bug bounty program.

## Safe harbor

We won't take action against good-faith research that stays within this
policy: use only accounts, keys and data you own.
