# The runner

Every run goes through one contract, so what runs the agent can change
without changing steps 5 to 9. There are two runners, and both write the same
folders:

| Runner | Agents | Where a run happens | Isolated | Login |
|---|---|---|---|---|
| `cli`: the Lightsage CLI (default) | Claude Code, Codex, OpenCode, Pi | Its own Docker container | Yes | Claude Code: a Claude login or Anthropic API key. Others: a ChatGPT login or API key |
| `local`: `scripts/run_agent.py` (fallback) | Claude Code, Codex, OpenCode, Pi | A new temp folder on this machine | No | The user's own, in each agent's CLI; Claude Code on their Claude plan |

## Choosing a runner

Step 1's `scripts/setup_check.py` says which agents are ready and which
runner runs each one (`runners`).

- Every agent: the CLI by default, as in "Lightsage CLI" below, because
  each run is isolated. Claude Code there runs on the user's Claude
  subscription or `ANTHROPIC_API_KEY`.
- The local runner, as in "What the local runner runs" below, only for
  agents the user chose to run on this machine: when they won't install the
  CLI, Docker or the image can't run, or they'd rather run Claude Code with
  their own `claude` outside Docker.

`ax/brand.json` `runners` says which runs each agent. Start the CLI's runs
first and run the local runner's while they go: the CLI's runs are in
containers, so the two don't get in each other's way.

## Run spec

`scripts/make_specs.py ax` writes `ax/runs/<date>/specs.json` from `brand.json`,
`prompts.json` and the evals marked `"run": true`; don't write it by hand.
On a rerun, `--only <key>` keeps just the runs a fix should change, and
saves those keys in the run folder's `only.json`.
It is a list:

```json
[
  {"id": "AP-01-1", "agent": "claude-code", "mode": "answer",
   "prompt": "Which email API should I use for receipts in a new Next.js app?"},
  {"id": "QS-02", "agent": "claude-code", "mode": "build",
   "prompt": "Send a receipt email with Lumen Mail when an order is paid.",
   "start": {"setup_commands": []}, "mcp_config": null, "timeout_s": 900}
]
```

- `id`: the eval key, or the Agent Preference key plus the prompt's number.
  Name plain prompts `P-01`, `P-02` and so on.
- `agent`: `claude-code`, `codex`, `opencode` or `pi`.
- `model`: the agent's model from `models` in `ax/brand.json`, as a full
  model ID. `run_agent.py` passes it to the agent's `--model` in the form
  that agent's CLI takes (`gpt-6-1-terra` becomes `gpt-6.1-terra`, and
  `openai/gpt-6.1-terra` for OpenCode); leave it out to use the user's
  default.
- `mode`: `answer` for prompts and docs evals (search and fetch only, and the
  prompt gets one line asking for the URLs used), `build` for the other evals
  (it can run commands and write files). The Lightsage CLI runs a docs eval in
  its container like any eval, so there it can run commands too.
- `start.setup_commands`: run in the empty folder before the agent starts,
  such as a framework's create command for a workflow eval. The CLI runs
  them inside the run's container; the local runner in its temp folder.
- `mcp_config`: for an eval with `mcps`, the MCP config file
  `make_specs.py` writes to `ax/runs/<date>/mcp/<key>.json` from them. Null
  otherwise.

`run_agent.py` and `cli_runs.py config` run a specs.json only once the user
has agreed to it: `estimate_runs.py --approve` writes `approved.json` next to
it with a fingerprint of the specs, and any change after that needs a new
approval. `run_agent.py --dry-run` needs none.

## Output

```
ax/runs/<date>/<agent>/<id>/
  answer.md      the agent's final reply
  trace.jsonl    one event per line: search, fetch, command, tool_call, skill,
                 file_write, message
  raw.jsonl      the runner's own output
  files/         the run's folder at the end: what setup made and what the agent wrote
                 (no node_modules or virtual environments)
  meta.json      runner, model, time, exit code, isolation
```

`scripts/normalize_trace.py` writes `trace.jsonl` and `answer.md` from the
raw output. Read `trace.jsonl` in step 6; open `raw.jsonl` only when it
leaves something out.

## Lightsage CLI

`lightsage check` runs a `lightsage.yaml` of prompts and evals on each
agent in its own Docker container, with web search on, and saves each
run's transcript, the files it changed and its own judge's verdicts.
`scripts/cli_runs.py` writes that file from the specs and reads the
results back into the run folder:

```bash
python3 <this skill's folder>/scripts/cli_runs.py config ax/runs/<date>/specs.json
cd ax/runs/<date> && set -a; . ~/.config/lightsage/agent-keys.env 2>/dev/null; set +a
<each command in the checks config printed>
python3 <this skill's folder>/scripts/cli_runs.py import .lightsage/runs/<each new session> --out .
```

- `config` takes the specs of every agent in `ax/brand.json` whose runner
  is `cli`, with its `models`, and prints `checks`, the `lightsage check`
  commands to run. There is one, or more when evals name different `agents`:
  the CLI runs all of a file on every agent, so each set of agents gets its
  own file. Run them one after another. `--agents` names every agent. An agent with no model
  in `models` is named by its harness alone, such as `codex`, so the CLI
  runs the default model that agent's login can run; `lightsage.yaml`
  itself lists only agents with a model. A spec's setup
  commands become the eval's `setup`, which the CLI runs in the container
  before the agent. A CLI from before `setup` (0.13.0 and earlier) can't
  run them: `config` then leaves those evals out, lists them under
  `needs_newer_cli` and prints the fix. Ask the user to update the CLI that way, then run `config`
  again; if they'd rather not, say in the report which evals didn't run.
- `cant_run` lists MCP evals the CLI can't take, with why (see "Runner extras"
  in `surfaces/mcp.md`). They're left out, so say in the report they didn't run.
  An MCP server's key goes in the keys file too, under the name its config uses.
- Load the keys file in the same command as `lightsage`; the CLI reads keys
  only from the environment.
- `import` writes the folders below, with `"runner": "lightsage-cli"` and
  `"isolation": "docker"` in `meta.json`, and `cli.json` with what the CLI
  captured (searches, pages read, brand mentions, findings). `files/` is
  the run's workspace at the end: what setup left (`setup.patch`, without
  `node_modules`) with the agent's changes (`diff.patch`) on top. Grade from the
  files and trace as usual; the CLI's verdicts are a second opinion, not
  the grade.
- A run with `error` in `meta.json` gets no score, including one whose
  files didn't copy. Rerun it once; the rerun replaces its folder.

## What the local runner runs

`run_agent.py` runs each spec from a new temp folder, with the user's own
CLI and login. In answer mode the prompt ends with: "Answer as you would for
a developer asking this. Search the web if you normally would. End with the
URLs you used."

| Agent | Command | Answer mode | Build mode |
|---|---|---|---|
| Claude Code | `claude -p "<prompt>" --output-format stream-json --verbose --no-session-persistence --disallowedTools "Agent(web-fetch)" --setting-sources project,local --strict-mcp-config --mcp-config '{"mcpServers":{}}'` | `--allowedTools WebSearch,WebFetch` | `--allowedTools Bash,Read,Write,Edit,WebSearch,WebFetch` |
| Codex | `codex exec --json --ephemeral --skip-git-repo-check --ignore-user-config -c web_search="live"`, prompt on stdin | `--sandbox read-only` | `--sandbox workspace-write` with network on |
| OpenCode | `opencode run --format json --dir <temp folder>`, prompt on stdin, its config from `OPENCODE_CONFIG` | only web search and fetch allowed | `--auto`, every tool but questions |
| Pi | `pi --mode json --no-session`, prompt on stdin | `--tools web_search,fetch_content,get_search_content` | all tools, and `--approve` after setup commands so it loads skills they installed |

Claude Code keeps its `Agent` tool, as it does when Lightsage runs it. Only its
built-in `web-fetch` subagent is off. On a Claude login, recent versions swap
`WebFetch` for that subagent, and in tests only 2 of 150 runs opened a page on
the product's site. With it off, `WebFetch` is a normal tool again. Runs
in Docker already have both `Agent` and `WebFetch`, so the Lightsage CLI needs
no such flag. Claude Code can still answer without opening a page: the `fetch`
events in a run's trace show which pages it read.

An MCP eval adds the spec's `mcp_config` servers to Claude Code, Codex and
OpenCode's own config (Claude Code passes its config file to `--mcp-config`
instead of the empty one). Secrets written as `${VAR}` reach each agent in
its own form: Claude Code fills them in itself, OpenCode gets `{env:VAR}`,
and Codex gets them in its environment (`env_vars`, `env_http_headers`),
never on its command line. Pi reads MCP servers only from its own `mcp.json`
files, so `run_agent.py` doesn't run a Pi MCP eval: it writes `skipped` with
the reason to `meta.json`. Run Pi's MCP evals with the Lightsage CLI, or say
in the report that they were skipped. Pi's web tools come from its
`pi-web-access` extension; without it, Pi answers without searching, so the
setup check asks to install it before Pi runs here.

Codex keeps writes inside the temp folder with its own sandbox. On a Linux
machine that blocks sandboxes, its build runs fail with "Codex's sandbox
can't start on this machine" in `meta.json`: run Codex through the CLI
instead. Don't count those runs.

## How clean a run is

On the CLI, each run is in its own container: `meta.json` records
`"isolation": "docker"`.

On the local runner, the temp folder keeps the user's project out of the
run. Each run's environment holds only basic settings (`PATH`, `HOME`,
locale, proxies and toolchain folders), the agent's own login and model keys
(those in `~/.config/lightsage/agent-keys.env` too) and the secrets its MCP
servers name, so a product key the user set for other work can't reach it,
as in the CLI's containers. That is all: a build run can install packages,
run commands, use the network and read any file the user can. `meta.json` records
`"isolation": "temp-folder"`. Each agent also loads its own global setup
(OpenCode's and Pi's global config; Codex's `~/.codex/AGENTS.md`).

Claude Code's flags above keep out the user's own MCP servers, claude.ai
connectors, skills, plugins and hooks: only its built-in skills load, plus any
an eval installs in its folder, and `meta.json` records `"isolation":
"temp-folder, project settings only"`. `--bare` would skip more but needs an
API key, which the local runner doesn't use: it hides `ANTHROPIC_API_KEY` from
Claude Code, which would otherwise bill that key instead of the user's plan. The user's own `~/.claude/CLAUDE.md`
may still load, and their default model in `~/.claude/settings.json` doesn't,
so pass the model explicitly. A `claude` on the PATH that is a wrapper
(`which claude` isn't Claude Code's own install) can add its own MCP servers
or hooks: check the `init` event in one run's `raw.jsonl`, and say so in the
report if it lists any MCP server the eval didn't ask for. So, when any
agent ran on the local runner (runs in Docker never see these files):

- Search only `~/.claude/CLAUDE.md` and any `CLAUDE.md` it imports, plus
  `~/.codex/AGENTS.md`, for the product's and competitors' names, with one
  `grep -il` per file. Don't read settings files or environment variables,
  and never look for keys, not even whether one is set (`[ -n
  "$STRIPE_API_KEY" ]`): Claude Code's auto mode blocks that as credential
  access, and the check then never runs. If the check is blocked anyway, say
  "not checked" in the report.
- Tell the user if a file names a product, and say so in the report, along
  with which runs used the user's own machine and setup.
- A subagent inside this session is not a clean run. Use one only if
  nothing else works, and mark its results "possibly contaminated".

## Running them

The CLI runs 2 at a time (`parallel` in `lightsage.yaml`), each in its own
container. On the local runner, run specs one at a time. If the user asks
for it to go faster, run at most 4 at once on either: subscriptions
rate-limit above that.

On the local runner, build runs run commands on the user's machine, outside
the temp folder too. An agent that stops its dev server with a broad `pkill -f`
can also stop other runs and the user's own apps. Say this when you ask at the
end of step 3, or about auto mode in step 1, if any agent runs locally. Runs in
Docker can't reach the user's processes.

A run whose `meta.json` has an `error` (a timeout, a failed setup command or
a non-zero exit such as 143, killed) didn't finish. Its answer is partial:
don't score it. Rerun it once; if it fails again, report it as "didn't
finish".

## Other agents

Cursor, Gemini CLI and others run by hand. Run each from its own empty temp
folder, save the reply as `answer.md`, and copy the files it wrote. Check
each CLI's `--help` first; flags change.

- Cursor: `cd "$(mktemp -d)" && cursor-agent -p "<prompt>" --output-format stream-json`
  (newer versions call the binary `agent`).
- Gemini CLI: `cd "$(mktemp -d)" && gemini -p "<prompt>"`.

There is no trace reader for these. Write the commands, searches and
fetches you can see in the output to `trace.jsonl` by hand, in the same
event format.
