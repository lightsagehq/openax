#!/usr/bin/env python3
"""Run prompts and evals on the developer's own coding agents, one clean folder each.

    python3 run_agent.py ax/runs/<date>/specs.json [--out ax/runs/<date>] [--brand ax/brand.json] [--only QS-02] [--dry-run]

specs.json is a list of run specs (see references/runner.md):

    {"id": "QS-02", "agent": "claude-code", "model": "claude-opus-5-5", "mode": "build",
     "prompt": "...", "start": {"setup_commands": []},
     "mcp_config": null, "timeout_s": 900}

Each run gets a new temp folder, runs the setup commands there, then the
agent. It writes <out>/<agent>/<id>/ with answer.md, trace.jsonl, raw.jsonl,
files/ (what the agent wrote) and meta.json. --dry-run prints the commands.
It runs only specs the user approved (approved.json next to specs.json,
written by estimate_runs.py --approve); --dry-run needs no approval.

Runs Claude Code, Codex, OpenCode and Pi with the user's own installed CLI and
login, on this machine. A run's environment holds only basic settings, the
agent's own login and the eval's MCP secrets, not other keys the user has set.
The temp folder is the only other isolation: a build run can do anything the
user can, such as read their files. The Lightsage CLI runs agents in Docker instead
(references/runner.md).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import approval  # noqa: E402
import normalize_trace  # noqa: E402

ANSWER_TOOLS = "WebSearch,WebFetch"
BUILD_TOOLS = "Bash,Read,Write,Edit,WebSearch,WebFetch"
ANSWER_ENDING = (
    "Answer as you would for a developer asking this. "
    "Search the web if you normally would. End with the URLs you used."
)
# Keep the user's own MCP servers, claude.ai connectors, skills, plugins and hooks out of runs:
# only project settings load, and only the eval's own MCP config.
NO_MCP = '{"mcpServers":{}}'
# On a Claude login, Claude Code swaps WebFetch for a web-fetch subagent, and runs rarely opened a page.
# Hosted runs keep both Agent and WebFetch. Denying only that subagent gives local runs the same.
NO_FETCH_AGENT = ["--disallowedTools", "Agent(web-fetch)"]
ISOLATION = ["--setting-sources", "project,local", "--strict-mcp-config"]
SKIP_DIRS = {"node_modules", ".venv", "venv", ".git", "__pycache__", ".next", "dist", "build"}
BINARIES = {"claude-code": "claude", "codex": "codex", "opencode": "opencode", "pi": "pi"}
# Pi's web tools come from the pi-web-access extension.
PI_WEB_TOOLS = "web_search,fetch_content,get_search_content"
# Pi reads MCP servers only from its own mcp.json files, not from a flag, so a run here can't add the eval's.
PI_NO_MCP = "Pi takes MCP servers only from its own config files, so a local run can't give it the eval's server; run it with the Lightsage CLI"


def runner_for(brand: dict[str, Any], agent: str) -> str:
    """What runs an agent: brand.json `runners`, else the Lightsage CLI (as in cli_runs.py and estimate_runs.py)."""
    runner = (brand.get("runners") or {}).get(agent, "cli")
    return "local" if runner == "builtin" else runner  # `builtin` is the local runner's earlier name


def claude_login_env() -> dict[str, str]:
    """The environment without ANTHROPIC_API_KEY, which Claude Code would use, and bill, over the user's login."""
    return {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}


# What a run takes from the user's environment. Anything else stays out, as in the Lightsage CLI's
# containers: a product's API key set for other work, and the markers of a coding agent running
# this session (CLAUDECODE, AI_AGENT), which make some installers skip their questions.
BASE_ENV = re.compile(
    r"(PATH|HOME|USER|LOGNAME|SHELL|TMPDIR|TMP|TEMP|TERM|COLORTERM|LANG|LANGUAGE|TZ|DISPLAY|__CF_USER_TEXT_ENCODING"
    r"|LC_\w+|XDG_\w+|(HTTPS?|NO|ALL)_PROXY|(https?|no|all)_proxy"
    r"|SSL_CERT_(FILE|DIR)|REQUESTS_CA_BUNDLE|CURL_CA_BUNDLE|NODE_EXTRA_CA_CERTS"
    r"|HOMEBREW_(PREFIX|CELLAR|REPOSITORY)|NVM_(DIR|BIN)|VOLTA_HOME|PNPM_HOME|BUN_INSTALL|DENO_INSTALL"
    r"|PYENV_ROOT|RBENV_ROOT|GOPATH|GOROOT|GOBIN|CARGO_HOME|RUSTUP_HOME|JAVA_HOME|ANDROID_HOME|DOTNET_ROOT"
    r"|GEM_HOME|GEM_PATH|ASDF_DIR|ASDF_DATA_DIR)"
)
MODEL_KEYS = ("OPENAI_API_KEY", "OPENAI_BASE_URL", "ANTHROPIC_API_KEY", "OPENROUTER_API_KEY")
# Pi's web search (pi-web-access) reads its provider's key from the environment.
PI_SEARCH_KEYS = ("EXA_API_KEY", "TAVILY_API_KEY", "BRAVE_API_KEY", "PERPLEXITY_API_KEY", "GEMINI_API_KEY",
                  "JINA_API_KEY", "KAGI_API_KEY", "LINKUP_API_KEY", "PARALLEL_API_KEY", "XAI_API_KEY")
# Each agent's own login, model and search settings. Claude Code runs on the user's Claude login.
LOGIN_ENV = {
    "claude-code": ("CLAUDE_CONFIG_DIR",),
    "codex": ("CODEX_HOME", "CODEX_API_KEY", "OPENAI_API_KEY", "OPENAI_BASE_URL"),
    "opencode": ("OPENCODE_CONFIG_DIR", "EXA_API_KEY", *MODEL_KEYS),
    "pi": ("PI_CODING_AGENT_DIR", "PI_PACKAGE_DIR", *MODEL_KEYS, *PI_SEARCH_KEYS),
}
AGENT_KEYS_FILE = "~/.config/lightsage/agent-keys.env"


def agent_key_names(path: str = AGENT_KEYS_FILE) -> set[str]:
    """The names in the agent keys file (setup_check.py's), which the user keeps for their agents."""
    try:
        with open(os.path.expanduser(path), encoding="utf-8") as fh:
            lines = [line.strip() for line in fh]
    except OSError:
        return set()
    names = (line[len("export "):] if line.startswith("export ") else line for line in lines if not line.startswith("#"))
    return {n.partition("=")[0].strip() for n in names if "=" in n and n.partition("=")[0].strip().isidentifier()}


def secret_names(spec: dict[str, Any]) -> set[str]:
    """The ${VAR}s the eval's MCP servers use: secrets meant for this run."""
    return {m for server in mcp_servers(spec).values() for m in SECRET_REF.findall(json.dumps(server))}


def run_env(spec: dict[str, Any], agent: Optional[str] = None) -> dict[str, str]:
    """The environment for a run's setup commands (no agent) or its agent: no keys it wasn't meant to get."""
    keep = set(secret_names(spec))
    if agent:
        keep |= set(LOGIN_ENV.get(agent, ())) | agent_key_names()
    if agent == "claude-code":
        keep.discard("ANTHROPIC_API_KEY")  # Claude Code would bill it over the user's login
    return {k: v for k, v in os.environ.items() if BASE_ENV.fullmatch(k) or k in keep}


def native_model(agent: str, model: str) -> str:
    """Model IDs in ax/brand.json are the Lightsage CLI's (gpt-6-1-terra); each agent's own CLI wants its own form."""
    if agent == "claude-code" or "/" in model:
        return model
    model = re.sub(r"^gpt-(\d+)-(\d+)(-|$)", r"gpt-\1.\2\3", model)
    if agent == "opencode":
        vendor = "anthropic" if model.startswith("claude-") else "openai" if model.startswith("gpt-") else ""
        return f"{vendor}/{model}" if vendor else model
    return model


def prompt_text(spec: dict[str, Any]) -> str:
    return f"{spec['prompt']}\n\n{ANSWER_ENDING}" if spec.get("mode") == "answer" else spec["prompt"]


# MCP configs write secrets as ${VAR} (references/surfaces/mcp.md), which only Claude Code fills in itself.
SECRET_REF = re.compile(r"\$\{(\w+)\}")


def fill_in(value: Any) -> str:
    return SECRET_REF.sub(lambda m: os.environ.get(m.group(1), ""), str(value))


def mcp_servers(spec: dict[str, Any]) -> dict[str, Any]:
    if not spec.get("mcp_config"):
        return {}
    with open(spec["mcp_config"], encoding="utf-8") as fh:
        return json.load(fh).get("mcpServers") or {}


def toml_value(value: Any) -> str:
    if isinstance(value, dict):
        return "{" + ", ".join(f"{json.dumps(k)} = {toml_value(v)}" for k, v in value.items()) + "}"
    return json.dumps(value)


def claude_command(spec: dict[str, Any], work: str = "") -> dict[str, Any]:
    answer = spec.get("mode") == "answer"
    # Nobody is there to approve a tool, so the eval's own servers are allowed up front.
    tools = [ANSWER_TOOLS if answer else BUILD_TOOLS,
             *("mcp__" + re.sub(r"[^A-Za-z0-9_-]", "_", name) for name in mcp_servers(spec))]
    cmd = ["claude", "-p", prompt_text(spec), "--output-format", "stream-json", "--verbose",
           "--no-session-persistence", "--allowedTools", ",".join(tools),
           *NO_FETCH_AGENT, *ISOLATION, "--mcp-config", os.path.abspath(spec["mcp_config"]) if spec.get("mcp_config") else NO_MCP]
    if spec.get("model"):
        cmd += ["--model", spec["model"]]
    return {"cmd": cmd}


def codex_command(spec: dict[str, Any], work: str = "") -> dict[str, Any]:
    # Codex's own sandbox keeps writes in the temp folder; build runs get the network for installs.
    answer = spec.get("mode") == "answer"
    cmd = ["codex", "exec", "--json", "--ephemeral", "--skip-git-repo-check", "--ignore-user-config",
           "--sandbox", "read-only" if answer else "workspace-write",
           "-c", 'approval_policy="never"', "-c", 'web_search="live"']
    if not answer:
        cmd += ["-c", "sandbox_workspace_write.network_access=true"]
    if work:
        cmd += ["--cd", work]
    if spec.get("model"):
        cmd += ["--model", native_model("codex", spec["model"])]
    # Codex reads no ${VAR}: a secret reaches it in Codex's own environment, never on the command line.
    env: dict[str, str] = {}
    for name, server in mcp_servers(spec).items():
        conf: dict[str, Any] = {k: server[k] for k in ("command", "args", "url") if server.get(k)}
        # approval_policy="never" refuses an MCP tool that asks; this one runs without asking.
        conf["default_tools_approval_mode"] = "approve"
        for key, value in (server.get("env") or {}).items():
            if SECRET_REF.search(str(value)):
                env[key] = fill_in(value)
                conf.setdefault("env_vars", []).append(key)
            else:
                conf.setdefault("env", {})[key] = value
        for header, value in (server.get("headers") or {}).items():
            if SECRET_REF.search(str(value)):
                var = re.sub(r"\W", "_", f"OPENAX_MCP_{name}_{header}").upper()
                env[var] = fill_in(value)
                conf.setdefault("env_http_headers", {})[header] = var
            else:
                conf.setdefault("http_headers", {})[header] = value
        for key, value in conf.items():
            cmd += ["-c", f"mcp_servers.{name}.{key}={toml_value(value)}"]
    return {"cmd": cmd + ["-"], "stdin": prompt_text(spec), "env": env}


def opencode_command(spec: dict[str, Any], work: str = "") -> dict[str, Any]:
    answer = spec.get("mode") == "answer"
    permission = {"*": "deny", "websearch": "allow", "webfetch": "allow"} if answer else {"*": "allow", "question": "deny"}
    config: dict[str, Any] = {"$schema": "https://opencode.ai/config.json", "permission": permission,
                              "websearch": {"provider": "exa"}}
    mcp = {}
    for name, server in mcp_servers(spec).items():
        # OpenCode fills in {env:VAR}, and sends ${VAR} as it is.
        refs = {k: SECRET_REF.sub(r"{env:\1}", str(v))
                for k, v in (server.get("headers" if server.get("url") else "env") or {}).items()}
        if server.get("url"):
            mcp[name] = {"type": "remote", "url": server["url"], "headers": refs, "enabled": True}
        else:
            mcp[name] = {"type": "local", "command": [server["command"], *(server.get("args") or [])],
                         "environment": refs, "enabled": True}
    if mcp:
        config["mcp"] = mcp
    cmd = ["opencode", "run", "--format", "json"] + ([] if answer else ["--auto"]) + (["--dir", work] if work else [])
    if spec.get("model"):
        cmd += ["--model", native_model("opencode", spec["model"])]
    return {"cmd": cmd, "stdin": prompt_text(spec), "config": ("opencode.json", config),
            "env": {"OPENCODE_ENABLE_EXA": "1"}}


def pi_command(spec: dict[str, Any], work: str = "") -> dict[str, Any]:
    cmd = ["pi", "--mode", "json", "--no-session"]
    if (spec.get("start") or {}).get("setup_commands"):
        cmd.append("--approve")  # without it Pi ignores the skills setup installed in the folder
    if spec.get("mode") == "answer":
        cmd += ["--tools", PI_WEB_TOOLS]
    if spec.get("model"):
        cmd += ["--model", native_model("pi", spec["model"])]
    return {"cmd": cmd, "stdin": prompt_text(spec)}


COMMANDS = {"claude-code": claude_command, "codex": codex_command, "opencode": opencode_command, "pi": pi_command}
READERS = {"claude-code": "claude", "codex": "codex", "opencode": "opencode", "pi": "pi"}


def copy_files(src: str, dst: str) -> None:
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            path = os.path.join(root, name)
            target = os.path.join(dst, os.path.relpath(path, src))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copy2(path, target)


def run_one(spec: dict[str, Any], out: str) -> dict[str, Any]:
    agent = spec.get("agent", "claude-code")
    if agent not in COMMANDS:
        raise SystemExit(f"{spec['id']}: run_agent.py doesn't run {agent}; see references/runner.md")
    run_dir = os.path.join(out, agent, spec["id"])
    # A rerun replaces the earlier attempt, so files/ holds only this run's files.
    shutil.rmtree(run_dir, ignore_errors=True)
    os.makedirs(run_dir)
    if agent == "pi" and spec.get("mcp_config"):
        meta = {"id": spec["id"], "agent": agent, "mode": spec.get("mode", "build"), "runner": "local", "skipped": PI_NO_MCP}
        with open(os.path.join(run_dir, "meta.json"), "w", encoding="utf-8") as fh:
            json.dump(meta, fh, indent=2)
        return meta
    work = tempfile.mkdtemp(prefix="openax-")
    # The agent's own config goes beside the work folder, so files/ holds only what the agent wrote.
    side = tempfile.mkdtemp(prefix="openax-config-")
    # Claude Code also leaves out the user's own settings, MCP servers and plugins (ISOLATION).
    isolation = "temp-folder, project settings only" if agent == "claude-code" else "temp-folder"
    meta: dict[str, Any] = {"id": spec["id"], "agent": agent, "mode": spec.get("mode", "build"),
                            "runner": "local", "isolation": isolation, "started_at": time.time()}
    if spec.get("model"):
        meta["requested_model"] = spec["model"]
    try:
        for command in (spec.get("start") or {}).get("setup_commands") or []:
            subprocess.run(command, shell=True, cwd=work, check=True, timeout=600, stdin=subprocess.DEVNULL,
                           env=dict(run_env(spec), PWD=work))
        call = COMMANDS[agent](spec, work)
        # Some agents (OpenCode) work in $PWD, not the folder they start in.
        env = dict(run_env(spec, agent), PWD=work, **call.get("env", {}))
        if call.get("config"):
            name, data = call["config"]
            env["OPENCODE_CONFIG"] = os.path.join(side, name)
            with open(env["OPENCODE_CONFIG"], "w", encoding="utf-8") as fh:
                json.dump(data, fh)
        with open(os.path.join(run_dir, "raw.jsonl"), "w", encoding="utf-8") as raw:
            # An agent that reads no prompt from stdin gets none, so it can't wait on the terminal.
            stdin = {"input": call["stdin"]} if call.get("stdin") is not None else {"stdin": subprocess.DEVNULL}
            proc = subprocess.run(call["cmd"], cwd=work, env=env, text=True, stdout=raw, stderr=subprocess.STDOUT,
                                  timeout=spec.get("timeout_s", 900), **stdin)
        meta["exit_code"] = proc.returncode
        meta.update(normalize_trace.normalize(READERS[agent], os.path.join(run_dir, "raw.jsonl"), run_dir, mcp_servers(spec)))
        if proc.returncode != 0:
            # 143 or -15 is a kill. The answer is partial: never score it.
            meta["error"] = meta.get("error") or f"exited with code {proc.returncode}"
        copy_files(work, os.path.join(run_dir, "files"))
    except subprocess.TimeoutExpired:
        meta["error"] = "timed out"
    except subprocess.CalledProcessError as exc:
        meta["error"] = f"setup command failed: {exc.cmd}"
    finally:
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(side, ignore_errors=True)
        meta["ended_at"] = time.time()
        with open(os.path.join(run_dir, "meta.json"), "w", encoding="utf-8") as fh:
            json.dump(meta, fh, indent=2)
    return meta


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("specs", help="Path to specs.json")
    parser.add_argument("--out", help="Default: the folder specs.json is in")
    parser.add_argument("--only", action="append", help="Run only this spec id (repeatable)")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--brand", default="ax/brand.json", help="runs only agents whose runner there is local")
    args = parser.parse_args(argv)
    args.out = args.out or os.path.dirname(os.path.abspath(args.specs))
    brand: Optional[dict[str, Any]] = None
    if os.path.exists(args.brand):
        with open(args.brand, encoding="utf-8") as fh:
            brand = json.load(fh)
    with open(args.specs, encoding="utf-8") as fh:
        every_spec = json.load(fh)
    unapproved = None if args.dry_run else approval.problem(args.specs, every_spec)
    if unapproved:
        print(unapproved, file=sys.stderr)
        return 1
    specs = [s for s in every_spec if not args.only or s["id"] in args.only]
    # Without brand.json every agent runs here; with it, an agent missing from `runners` is the CLI's.
    cli = [s for s in specs if brand is not None and runner_for(brand, s.get("agent", "claude-code")) != "local"]
    specs = [s for s in specs if s not in cli]
    if cli:
        print(f"Skipping {len(cli)} runs the Lightsage CLI runs ({', '.join(sorted({s['agent'] for s in cli}))}).")
    missing = sorted({BINARIES.get(s.get("agent", "claude-code"), s.get("agent", "")) for s in specs}
                     - {b for b in BINARIES.values() if shutil.which(b)})
    if not args.dry_run and missing:
        print(f"Not on PATH: {', '.join(missing)}. See references/runner.md.", file=sys.stderr)
        return 1
    for spec in specs:
        if args.dry_run and spec.get("agent") == "pi" and spec.get("mcp_config"):
            print(json.dumps({"id": spec["id"], "agent": "pi", "skipped": PI_NO_MCP}))
            continue
        if args.dry_run:
            call = COMMANDS[spec.get("agent", "claude-code")](spec)
            print(json.dumps({"id": spec["id"], "agent": spec.get("agent", "claude-code"), "command": call["cmd"]}))
            continue
        meta = run_one(spec, args.out)
        print(f"{spec.get('agent', 'claude-code')} {spec['id']}: {meta.get('error') or meta.get('skipped') or 'done'} ({meta.get('events', 0)} events)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
