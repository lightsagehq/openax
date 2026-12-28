# OpenAX

A free skill that checks how coding agents read, pick and build with your
developer product. It runs on your own coding agent, needs no account, and
writes only local files unless you choose to send a run to Lightsage.

AX is agent experience: what happens when Claude Code, Codex, Cursor or
Copilot reads your docs, chooses between you and a competitor, or builds
with your API, SDK, CLI or MCP server. OpenAX checks two sides of it:

- **Preference:** would agents pick your product over a competitor?
- **Experience:** can agents read your docs and build with your product?

## The skill

| Skill | Ask your agent | What you get |
|---|---|---|
| [openax](skills/openax/SKILL.md) | "Run OpenAX on docs.acme.dev" | A report on what agents could read, who they picked and what they got wrong when building with you, the point where each failed run went wrong, and ranked fixes with drafts. |

A full check runs one loop, and you can stop after any step or start at one ("check my
docs", "investigate this run"):

1. **Set up.** Finds your surfaces (docs, API, SDK, CLI, MCP server, skills)
   and competitors, fetches your docs the way each agent does, and writes
   prompts and evals: a task a developer would type, the evaluation criteria
   from your docs, and the agents to run it on. It tries each eval's setup
   commands in a temp folder on your machine; [SECURITY.md](SECURITY.md) says
   what that can reach.
2. **Run.** Runs the ones you choose (5 evals per surface unless you pick
   another number) on your coding agents, each run in its own Docker
   container through the Lightsage CLI (or on your machine, if you choose),
   after asking, since it uses your agents' plans or keys.
3. **Investigate.** Reads each failed run's trace and finds where it went
   wrong: a 404, a blocked page, an old package written from memory.
4. **Act.** Ranks the fixes and drafts them: redirects, Markdown pages, an
   llms.txt or an AGENTS.md.

Everything goes in an `ax/` folder in your working directory. Each run gets
its own folder, `ax/runs/<date>/`, ending with its `report.md`.

## Install

### Claude Code

```bash
claude plugin marketplace add lightsagehq/openax
claude plugin install openax@openax
```

### Codex

```bash
codex plugin marketplace add lightsagehq/openax
codex plugin add openax@openax
```

Restart Codex or start a new session after installing.

### Any agent that reads skills (Cursor, Gemini CLI, OpenCode, Copilot and more)

```bash
npx skills add lightsagehq/openax
```

### Ask your agent

Paste this into your coding agent, with your product's domain in place of
`your-domain.com`:

```text
Install the OpenAX skill from https://github.com/lightsagehq/openax into this agent's skills folder, then run it on your-domain.com.
```

## Run it

In a folder where it can create `ax/`, ask your agent, with your own docs URL:

```text
Run OpenAX on docs.acme.dev
```

OpenAX first asks **“Quick check or full check?”** You can also ask directly,
for example, “Run a quick OpenAX check on docs.acme.dev.”

| | Quick check | Full check |
|---|---|---|
| Coverage | Docs site and the product surface you prioritize | Docs site and every supported surface the product ships |
| Agents | One | One to four |
| Evals | Write three, run up to three | Write about ten and pick about five per surface |
| Competitor preference | Skipped | Included |
| Result | Top problems, evidence and draft fixes | Full report and ranked fixes |

Quick checks use the same pretests and independent grading. You approve the
selected runs, with Docker as the default. The report gives individual outcomes
without an overall score. Ask for a full check later in the same folder to
reuse the three evals and their IDs.

For a full check, it stops at these points:

1. **Agents.** Pick any of Claude Code, Codex, OpenCode and Pi. It sends each
   one a short prompt to check that it works.
2. **Auto mode.** Say yes to use the defaults and skip the next two questions,
   unless the runs go over a limit you agree to. It still stops for anything
   that needs a key or a login.
3. **Models.** Pick a model for each agent.
4. **Approving the runs.** You see every prompt and eval, which evals it
   picked, and an estimate of the runs and tokens. Add, drop or edit any of
   them, then say yes.

When it's done, read `ax/runs/<date>/report.md`. Drafts of the top fixes are in
`ax/fixes/`; it changes your site or code only if you ask. To see what a
finished run looks like first, read the [examples](examples/): full checks on
Stripe, Shopify, Firecrawl, Neon and Trigger.dev.

After you ship a fix, ask it to rerun. It reruns only what the fix should
change, asks you to approve those runs, and compares them with the earlier
ones. Each eval runs once per agent, so one pass or fail is a sample.

### What's in `ax/`

Each step writes its files to `ax/`, so you can stop after any step, edit a
file and come back. Start with the report. The rest is what it points to,
plus files the scripts keep for themselves.

```text
ax/
├── brand.json              the product, its surfaces, competitors and agents
├── site-check.md           whether agents can fetch and read the docs pages
├── site-check.json         the raw fetch results the summary is built from
├── setup/
│   ├── questions.json      what developers ask about the product, and where
│   ├── prompts.json        preference prompts: would an agent pick you?
│   ├── evals.json          build evals, with their pass and fail criteria
│   ├── known-good/         a right answer for each eval, to test the criteria
│   ├── without-docs/       each eval answered with the web off
│   └── pretest.json        which evals passed without docs, so don't run
├── runs/<date>/            one folder per run; a second run that day is <date>-2
│   ├── report.md           read this first
│   ├── results.json        each run's grade, criterion by criterion, with evidence
│   ├── investigations/     where each failed run or lost prompt went wrong
│   ├── cited-urls.json     the URLs the answers cited, and whether they load
│   ├── <agent>/<id>/       one folder per agent run
│   │   ├── answer.md       the agent's final reply
│   │   ├── trace.jsonl     each step: searches, pages fetched, commands, files written
│   │   ├── files/          the project at the end, with what the agent wrote
│   │   ├── raw.jsonl       the agent's own log
│   │   └── meta.json       model, runner, time and exit code
│   └── specs.json, approved.json, lightsage.yaml   what you approved, and the runner's input
├── tasks.json              every fix, ranked
├── fixes/                  drafts of the top fixes
└── lightsage-bundle.json   the whole check in one file, for Lightsage to import
```

The setup, tasks, fixes and bundle belong to the product and carry over to a
rerun. Everything a run makes stays in its own `runs/<date>/` folder, so runs
never mix.

## Requirements

- A coding agent that can run shell commands and fetch web pages.
- Python 3.9 or newer. The scripts use only the standard library,
  except that reading a YAML API spec needs PyYAML.
- To run evals automatically: the [Lightsage CLI](https://github.com/lightsagehq/lightsage-cli)
  and Docker, which run each agent in its own container. Claude Code runs there
  on your Claude subscription or an Anthropic API key, and Codex on a ChatGPT
  login or an OpenAI API key. OpenCode and Pi run OpenAI models on a ChatGPT login
  or an OpenAI API key, and Claude models on an Anthropic or OpenRouter API key,
  since Anthropic allows a Claude subscription only in Claude Code. Without them,
  the skill can run any agent on
  your machine instead, on your own login. Those runs aren't isolated: an agent can
  install packages, run commands and read any file you can.

## What it doesn't do

It runs once, on your machine, with your agent, on your network. It can't
show how every agent and model sees you, how that changes week to week, or
which fixes moved the numbers. Fetches come from your IP, so a bot check
that trusts your network can pass here and still block an agent in the
cloud.

[Lightsage](https://lightsage.com/?utm_source=openax&utm_medium=skill&utm_campaign=openax&utm_content=readme) runs the same evals with many agents in
clean cloud sandboxes and tracks them over time. When the run ends, your
agent asks whether to set it up. Say yes, and it sends the run to Lightsage
and gives you a link that works for 30 minutes. Sign up and approve, and
your workspace opens with the product, competitors, prompts, evals and fixes from the run already in it.
Your agent can then keep working with Lightsage in the same chat.

The run is saved in `ax/lightsage-bundle.json`, so you can also upload it
yourself at https://app.lightsage.com/welcome/openax?utm_source=openax&utm_medium=skill&utm_campaign=openax&utm_content=readme.

## Contributing

Issues and pull requests are welcome. A new surface is a file in
`skills/openax/references/surfaces/`, plus its name in the surface lists in the
bundle schema and the `bundle.py`, `check_evals.py` and `find_questions.py`
scripts. To report a security problem, see [SECURITY.md](SECURITY.md). Run the tests with:

```bash
python3 -m unittest discover -s tests
python3 -I -m unittest discover -s tests/scripts
```

## License

MIT
