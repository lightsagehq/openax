#!/usr/bin/env python3
"""Check the agents in ax/brand.json can run, and list what the user has to set up.

    python3 setup_check.py --choose
    python3 setup_check.py --agents claude-code,codex,opencode,pi
    python3 setup_check.py --agents claude-code:claude-opus-5-5,pi:gpt-6-1-terra

--choose lists the four agents for the question that picks which ones run:
`{"choices": [{"agent", "label", "description", "recommended"}]}`, each saying
whether the agent is signed in here (without the CLI, what it runs on). It
sends no prompt and uses no quota.

An agent is a harness, or a harness and model. With a model, the check also says
whether this machine's logins can run that model.

With the Lightsage CLI installed, it runs `lightsage doctor --agents ... -o json`
(Docker, the runtime image and each agent's login), and the CLI runs every agent
in Docker, each run in its own container. That is the default, Claude Code
included, on the user's Claude login or an Anthropic API key.

Every problem that blocks an agent offers running it on this machine instead,
on the local runner (`run_agent.py`) with its own CLI and login, from a new temp
folder each, not isolated. Pass the agents the user chose with --local
(`--local claude-code`), or --local alone for all of them.

--test-run sends each agent one short prompt, in Docker and on this machine.
On this machine nothing else checks a login: without --test-run an installed
agent counts as ready, and `untested` lists it.

It prints one JSON object:

    {"runner": "cli" | "local" | "none",
     "ready": ["claude-code"],
     "runners": {"claude-code": "local", "codex": "cli"},   # what runs each ready agent
     "models": {"codex": ["gpt-6-1-terra", ...]},   # models each CLI agent can run
     "problems": [{"agent": "codex", "check": "agent", "status": "missing",
                   "message": "...", "fix": "...",
                   "question": "...", "options": [{"label": "...", "description": "..."}]}]}

Each problem carries the question to ask the user and its options, so the agent
can show them in its question picker. It never reads or prints a key.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Callable, Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_agent  # noqa: E402

KEYS_FILE = "~/.config/lightsage/agent-keys.env"
CLAUDE_KEY_URL = "https://platform.claude.com/settings/keys"
OPENAI_KEY_URL = "https://platform.openai.com/api-keys"
DONE = "Pick this once it's done, and the check runs again."
INSTALL_SCRIPT = "curl -fsSL https://raw.githubusercontent.com/lightsagehq/lightsage-cli/main/scripts/install.sh | bash"
# Where the install script puts the CLI when it can't write to /usr/local/bin, which is often not on PATH.
SCRIPT_DIR = "~/.local/bin"
NAMES = {"claude-code": "Claude Code", "codex": "Codex", "opencode": "OpenCode", "pi": "Pi"}
OPENROUTER_KEY_URL = "https://openrouter.ai/settings/keys"

# doctor gives each test run up to 120 seconds, one agent after another.
DOCTOR_SECONDS = 120
TEST_RUN_SECONDS = 150

# What a failed local test prompt says when the plan or key has run out, and when the login is the problem.
OUT_OF_USAGE = re.compile(r"\b(usage|session|weekly|rate|spend(ing)?) limit|\b\d+[- ]hour limit\b|\brate_limit(?:_error)?\b|quota|out of (?:usage )?credits|credit balance|insufficient (credits|balance)|hit your limit|too many requests|\b429\b", re.I)
SIGNED_OUT = re.compile(r"\blog(ged)? ?in\b|/login|\bsign(ed)? ?in\b|unauthori[sz]ed|authenticat|api key|token (has )?expired|\b401\b", re.I)
SIGN_IN = {"claude-code": "Run `claude` in a terminal, then /login", "codex": "Run `codex login` in a terminal",
           "opencode": "Run `opencode auth login` in a terminal", "pi": "Run `pi` in a terminal, then /login"}

Runner = Callable[[List[str]], "subprocess.CompletedProcess[str]"]
# Returns a local probe status on failure, or None on success.
Tester = Callable[[str, str], Optional[str]]


def load_keys(path: str = KEYS_FILE) -> Dict[str, str]:
    """Reads `export VAR=value` lines from the keys file. The values never leave this process's children."""
    keys: Dict[str, str] = {}
    try:
        with open(os.path.expanduser(path)) as f:
            for line in f:
                line = line.strip()
                if line.startswith("export "):
                    line = line[len("export "):]
                name, sep, value = line.partition("=")
                if sep and name.isidentifier() and not line.startswith("#"):
                    keys[name] = value.strip().strip("'\"")
    except OSError:
        pass
    return {k: v for k, v in keys.items() if v}


def doctor_timeout(cmd: List[str]) -> int:
    if "--test-run" not in cmd:
        return DOCTOR_SECONDS
    agents = cmd[cmd.index("--agents") + 1].split(",") if "--agents" in cmd else []
    return DOCTOR_SECONDS + TEST_RUN_SECONDS * max(len(agents), 1)


def _run(cmd: List[str]) -> "subprocess.CompletedProcess[str]":
    env = {**load_keys(), **os.environ}
    return subprocess.run(cmd, capture_output=True, text=True, timeout=doctor_timeout(cmd), env=env)


def key_option(var: str, url: str) -> Dict[str, str]:
    return {
        "label": "Use an API key",
        "description": f"Create a key at {url}, add `export {var}=...` to {KEYS_FILE}, "
        f"run `chmod 600 {KEYS_FILE}`, and never paste it in this chat. {DONE}",
    }


LOCAL_OPTION = {
    "label": "Run on this machine (not isolated)",
    "description": "Run the agents you have installed with your own logins, each from a new temp folder. "
    "Build runs can install packages, run commands and read any file you can; Docker would keep each run in its own container.",
}
LOCAL_CLAUDE_OPTION = {
    "label": "Use your own Claude login on this machine (not isolated)",
    "description": "Run Claude Code with your own `claude` and plan, no key, each run from a new temp folder. "
    "Build runs can install packages, run commands and read any file you can.",
}
BINARIES = {"claude-code": "claude", "codex": "codex", "opencode": "opencode", "pi": "pi"}
INSTALL = {"claude-code": "npm install -g @anthropic-ai/claude-code", "codex": "npm install -g @openai/codex",
           "opencode": "npm install -g opencode-ai", "pi": "npm install -g @earendil-works/pi-coding-agent && pi install npm:pi-web-access"}


def skip_option(agent: str) -> Dict[str, str]:
    return {"label": f"Skip {agent}", "description": f"Run without {agent}, and say so in the report."}


def ask(problem: Dict[str, Any]) -> Dict[str, Any]:
    """Adds the question and options for one failed check."""
    agent, check = problem.setdefault("agent", ""), problem["check"]
    if check == "docker":
        # doctor's message says whether Docker is missing or only stopped, and its fix matches.
        missing = "isn't installed" in problem.get("message", "")
        if missing:
            problem["question"] = "Docker isn't installed. The Lightsage CLI runs each agent in a Docker container."
            fix = problem.get("fix") or "Install Docker Desktop (https://docs.docker.com/get-docker/) or OrbStack, or run `brew install colima docker && colima start`"
        else:
            problem["question"] = "Docker isn't running. The Lightsage CLI runs each agent in a Docker container."
            fix = problem.get("fix") or "Open Docker Desktop or OrbStack, or run `colima start`"
        problem["options"] = [
            {"label": "Install Docker" if missing else "Start Docker", "description": f"{fix.rstrip('.')}. {DONE}"},
            LOCAL_OPTION,
        ]
    elif check == "image":
        problem["question"] = "The Lightsage runtime image isn't on this machine yet."
        problem["options"] = [
            {"label": "Pull the image", "description": f"Run `{problem.get('fix', 'docker pull <image>')}`. {DONE}"},
            LOCAL_OPTION,
        ]
    elif check == "cli" and problem.get("status") == "timeout":
        problem["question"] = "`lightsage doctor` didn't finish, so the setup check has no answer."
        problem["options"] = [
            {"label": "Try again", "description": f"Run `lightsage doctor` in a terminal to see where it stops. {DONE}"},
            LOCAL_OPTION,
        ]
    elif check == "cli" and problem.get("status") == "not_on_path":
        problem["question"] = f"The Lightsage CLI is installed in {SCRIPT_DIR}, but that folder isn't on your PATH."
        problem["options"] = [
            {"label": "Add it to PATH", "description": f"{problem['fix']}. {DONE}"},
            LOCAL_OPTION,
        ]
    elif check == "cli" and problem.get("status") == "failed":
        problem["question"] = "This Lightsage CLI can't check agents yet. It needs a newer version."
        problem["options"] = [
            {"label": "Update the Lightsage CLI", "description": f"Run `brew upgrade lightsage`, or `{INSTALL_SCRIPT}` if you didn't install it with Homebrew. {DONE}"},
            LOCAL_OPTION,
        ]
    elif check == "cli":
        problem["question"] = ("The Lightsage CLI runs each agent in Docker, each run in its own container, "
                               "so runs can't touch your machine. It isn't installed.")
        problem["options"] = [
            {"label": "Install the Lightsage CLI (recommended)",
             "description": "Run `brew install lightsagehq/tools/lightsage`. If you don't have Homebrew or it stops with an error, "
             f"run `{INSTALL_SCRIPT}` instead. Have Docker running. {DONE}"},
            LOCAL_OPTION,
        ]
    elif check == "installed":
        name = NAMES.get(agent, agent)
        problem["question"] = f"{name} isn't installed on this machine."
        problem["options"] = [
            {"label": f"Install {name}", "description": f"Run `{INSTALL.get(agent, '')}`, then sign in. {DONE}"},
            skip_option(name),
        ]
    elif check == "extension":
        problem["question"] = "Pi can't search the web without its pi-web-access extension, so its answers would come from memory."
        problem["options"] = [
            {"label": "Install pi-web-access", "description": f"Run `pi install npm:pi-web-access`. {DONE}"},
            skip_option("Pi"),
        ]
    elif check == "local_test_run":
        name = NAMES[agent]
        status = problem["status"]
        sign_in = {"label": f"Sign in to {name}", "description": f"{SIGN_IN[agent]}, and finish in the browser. {DONE}"}
        if status == "out_of_usage":
            message = f"{name} reached a usage limit on this machine."
            problem["options"] = [{"label": "Try again", "description": f"Wait for the limit to reset, or add credits. {DONE}"}]
        elif status == "signed_out":
            message = f"{name} couldn't authenticate on this machine."
            problem["options"] = [sign_in]
        elif status == "launch_failed":
            message = f"The local test for {name} couldn't run."
            problem["options"] = [{"label": "Try again", "description": f"Check that `{BINARIES[agent]}` starts in a terminal. {DONE}"}]
        else:
            message = (f"{name} didn't answer within {TEST_RUN_SECONDS} seconds." if status == "timeout"
                       else f"{name} didn't answer the test prompt on this machine.")
            problem["options"] = [{"label": "Try again", "description": f"Run the test again. {DONE}"}, sign_in]
        if agent in ("opencode", "pi") and status != "launch_failed":
            problem["options"].append({"label": "Try another model",
                                       "description": f"Choose a model available to {name} on this machine and test it."})
        problem["message"] = problem["question"] = message
        problem["options"].append(skip_option(name))
    elif check == "test_run":
        # The login check passed, so signing in again rarely helps; doctor's message says what went wrong.
        name = NAMES.get(agent, agent)
        problem["question"] = f"{name} is signed in, but its test run failed: {problem.get('message', '')}"
        problem["options"] = [
            {"label": "Try again", "description": f"Run the test again: an agent that timed out often answers on a second try. {DONE}"},
            skip_option(name),
        ]
    elif agent == "claude-code":
        expired = problem.get("status") == "expired"
        problem["question"] = "Your Claude Code login has expired." if expired else "Claude Code isn't signed in."
        problem["options"] = [
            {"label": "Sign in with Claude", "description": "Install Claude Code if it isn't (https://code.claude.com), run `claude` in a terminal "
             f"and sign in with your Claude account. Runs use your Claude plan. {DONE}"},
            key_option("ANTHROPIC_API_KEY", CLAUDE_KEY_URL),
            skip_option("Claude Code"),
        ]
    elif check == "model":
        name = NAMES.get(agent, agent)
        problem["question"] = f"{name} can't run {problem['model']} with the logins on this machine. {problem.get('message', '')}".strip()
        problem["options"] = [
            {"label": "Add the login it needs", "description": f"Follow the message above. Put any key in {KEYS_FILE}, "
             f"run `chmod 600 {KEYS_FILE}`, and never paste it in this chat. {DONE}"},
            {"label": "Pick another model", "description": f"Choose one of the models {name} can run: {', '.join(problem.get('runnable', [])[:6]) or 'none yet'}."},
            skip_option(name),
        ]
    elif agent in ("opencode", "pi"):
        name = NAMES[agent]
        login = "`! opencode auth login`" if agent == "opencode" else "`! pi`, then /login"
        problem["question"] = (f"{name} isn't signed in. It runs GPT models on a ChatGPT login or an OpenAI key, "
                               "and Claude models on an Anthropic or OpenRouter key, never your Claude login.")
        problem["options"] = [
            {"label": "Sign in with ChatGPT", "description": f"Run {login} here, or `! codex login` (it's shared), "
             f"and finish in the browser. Runs use your ChatGPT plan. {DONE}"},
            {"label": "Use an API key", "description": f"Add `export OPENAI_API_KEY=...` for GPT models, or "
             f"`export ANTHROPIC_API_KEY=...` or `export OPENROUTER_API_KEY=...` ({OPENROUTER_KEY_URL}) for Claude "
             f"models, to {KEYS_FILE}. Run `chmod 600 {KEYS_FILE}`, and never paste a key in this chat. {DONE}"},
            skip_option(name),
        ]
    elif agent == "codex":
        expired = problem.get("status") == "expired"
        problem["question"] = "Your Codex login has expired." if expired else "Codex isn't signed in."
        problem["options"] = [
            {"label": "Sign in with ChatGPT", "description": f"Run `! codex login` here and finish in the browser. Runs use your ChatGPT plan. {DONE}"},
            key_option("OPENAI_API_KEY", OPENAI_KEY_URL),
            skip_option("Codex"),
        ]
    else:
        problem["question"] = f"{agent or check} isn't ready: {problem.get('message', '')}"
        problem["options"] = [
            {"label": "Fix it", "description": f"{problem.get('fix', '')} {DONE}".strip()},
            skip_option(agent or check),
        ]
    if problem.get("status") == "failed" and "quota" in (problem.get("fix", "") + problem.get("message", "")).lower():
        problem["question"] = f"{NAMES.get(agent, agent)} can sign in, but the account behind its login or key is out of quota."
    return problem


def from_doctor(report: Dict[str, Any], agents: List[str]) -> Dict[str, Any]:
    ready: List[str] = []
    problems: List[Dict[str, Any]] = []
    test_failed = set()
    for c in report.get("checks", []):
        if c.get("name") == "test_run" and c.get("status") != "ok":
            test_failed.add(c.get("agent"))
    for c in report.get("checks", []):
        name, status, agent = c.get("name"), c.get("status"), c.get("agent", "")
        if agent and agent not in agents:
            continue
        if status in ("ok", "skipped"):
            if name == "agent" and status == "ok" and agent in agents and agent not in test_failed:
                ready.append(agent)
            continue
        if name == "test_run" and "quota" in (c.get("fix", "") + c.get("message", "")).lower():
            name = "agent"  # out of quota: another login or key helps, so ask like a login problem
        problems.append(ask({"agent": agent, "check": name, "status": status,
                             "message": c.get("message", ""), "fix": c.get("fix", "")}))
    blocked = any(p["check"] in ("docker", "image") for p in problems)
    return {"runner": "cli", "ready": [] if blocked else ready, "problems": problems}


def vendor(model: str) -> str:
    return "anthropic" if model.startswith("claude") else "openai" if model.startswith(("gpt", "o")) else model.split("-")[0]


def with_models(result: Dict[str, Any], requested: List[str], run: Runner) -> Dict[str, Any]:
    """Adds the models each ready agent can run, from `lightsage agents`, and a problem for a chosen model it can't."""
    try:
        listing = json.loads(run(["lightsage", "agents", "-o", "json"]).stdout)
    except ValueError:
        listing = None
    if not isinstance(listing, list):
        return result
    by_harness = {a.get("harness"): a.get("models", []) for a in listing if isinstance(a, dict)}
    runnable = {h: [m["model"] for m in ms if m.get("runnable")] for h, ms in by_harness.items()}
    result["models"] = {h: runnable.get(h, []) for h in result["ready"]}
    # The test run uses the default model; OpenCode and Pi may still run another vendor's models on another login.
    for p in result["problems"]:
        default = next((m.get("model") for m in by_harness.get(p["agent"], []) if m.get("default")), "")
        others = [m for m in runnable.get(p["agent"], []) if vendor(m) != vendor(default)]
        if p["agent"] in ("opencode", "pi") and p.get("status") == "failed" and others:
            p["question"] += f" It can still run other models on your other logins, such as {', '.join(others[:3])}."
            p["options"].insert(0, {"label": "Use another model",
                                    "description": f"Run {NAMES[p['agent']]} on one of: {', '.join(others[:6])}."})
    for agent_id in requested:
        harness, _, model = agent_id.partition(":")
        if not model or harness not in result["ready"]:
            continue
        entry = next((m for m in by_harness.get(harness, []) if m.get("model") == model), None)
        if entry and entry.get("runnable"):
            continue
        reason = entry.get("reason", "") if entry else f"Lightsage doesn't list {model} for {NAMES.get(harness, harness)}."
        result["ready"].remove(harness)
        result["problems"].append(ask({"agent": harness, "check": "model", "status": "not_allowed", "model": model,
                                       "message": reason, "runnable": result["models"].pop(harness, [])}))
    return result


def check(agents: List[str], which: Callable[[str], Optional[str]] = shutil.which, run: Runner = _run,
          test_run: bool = False, local: Optional[List[str]] = None, tester: Optional[Tester] = None) -> Dict[str, Any]:
    """The CLI runs every agent in Docker by default, Claude Code too; `local` lists agents the user chose to run on this machine."""
    harnesses = list(dict.fromkeys(a.partition(":")[0] for a in agents))
    on_machine = [h for h in harnesses if local is not None and (not local or h in local)]
    in_docker = [h for h in harnesses if h not in on_machine]
    models = {h: model for h, _, model in (a.partition(":") for a in agents) if model}
    result = local_check(on_machine, which, run, models, (tester or local_test) if test_run else None) if on_machine else {"ready": [], "runners": {}, "problems": []}
    if not in_docker:
        return result
    if not which("lightsage") and which(os.path.expanduser(f"{SCRIPT_DIR}/lightsage")):
        cli = {"ready": [], "runners": {}, "problems": [ask({
            "check": "cli", "status": "not_on_path", "message": f"The Lightsage CLI is in {SCRIPT_DIR}, which isn't on PATH",
            "fix": "Add `export PATH=\"$HOME/.local/bin:$PATH\"` to your shell profile (~/.zshrc or ~/.bashrc), "
                   "then restart your coding agent and continue this chat"})]}
    elif not which("lightsage"):
        cli = {"ready": [], "runners": {}, "problems": [ask({
            "check": "cli", "status": "missing", "message": "The Lightsage CLI isn't installed",
            "fix": "brew install lightsagehq/tools/lightsage"})]}
    else:
        cmd = ["lightsage", "doctor", "--agents", ",".join(in_docker), "-o", "json"]
        if test_run:
            cmd.append("--test-run")
        try:
            res = run(cmd)
            report = json.loads(res.stdout)
        except subprocess.TimeoutExpired as e:
            cli = {"ready": [], "problems": [ask({
                "check": "cli", "status": "timeout",
                "message": f"lightsage doctor didn't finish in {int(e.timeout)} seconds", "fix": "Run lightsage doctor in a terminal"})]}
        except ValueError:
            # An older CLI without `doctor`.
            cli = {"ready": [], "problems": [ask({
                "check": "cli", "status": "failed",
                "message": (res.stderr or res.stdout).strip()[:300] or "lightsage doctor printed nothing",
                "fix": "Update the Lightsage CLI"})]}
        else:
            cli = with_models(from_doctor(report, in_docker), [a for a in agents if a.partition(":")[0] in in_docker], run)
        cli["runners"] = {a: "cli" for a in cli["ready"]}
        # Claude Code without a key, or on a CLI too old for doctor, can still run on the user's own `claude`, not isolated.
        for p in cli["problems"]:
            if (p["agent"] == "claude-code" or (p["check"] == "cli" and p["status"] == "failed" and "claude-code" in in_docker)) and which("claude"):
                p["options"].insert(1, LOCAL_CLAUDE_OPTION)
    ready = [h for h in harnesses if h in result["ready"] or h in cli["ready"]]
    out = {"runner": "cli" if cli["ready"] else "local" if result["ready"] else "none", "ready": ready,
           "runners": {h: (cli["runners"].get(h) or result["runners"][h]) for h in ready},
           "problems": cli["problems"] + result["problems"]}
    if cli.get("models"):
        out["models"] = cli["models"]
    if result.get("untested"):
        out["untested"] = result["untested"]
    return out


def pi_can_search(run: Runner) -> bool:
    """Pi's web tools come from the pi-web-access extension, which `pi list` shows when it's installed."""
    try:
        return "pi-web-access" in run(["pi", "list"]).stdout
    except (OSError, subprocess.SubprocessError):
        return False


def read(path: str) -> str:
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def said(raw: str) -> str:
    """What an agent's output gives as the reason it failed: the line about its login or plan, else the last one."""
    lines: List[str] = []
    for line in raw.splitlines():
        try:
            item = json.loads(line)
        except ValueError:
            item = line
        if isinstance(item, str):
            found = item
        elif not isinstance(item, dict):
            continue
        elif item.get("type") == "result":
            found = item.get("result")
        else:
            error = item.get("error")
            if isinstance(error, dict):
                data = error.get("data")
                error = error.get("message") or (data.get("message") if isinstance(data, dict) else data)
            message = item.get("message")
            found = error or (message.get("errorMessage") if isinstance(message, dict) else message)
        # Some versions emit only a machine-readable reason on the assistant event.
        if found in ("rate_limit", "rate_limit_error"):
            return found
        if isinstance(found, str) and " " in found.strip():
            lines.append(" ".join(found.split())[:300])
    return next((x for x in lines if OUT_OF_USAGE.search(x) or SIGNED_OUT.search(x)), lines[-1] if lines else "")


def local_test(agent: str, model: str = "") -> Optional[str]:
    """Runs as an eval would, so it uses the same command, login and environment."""
    spec = {"id": "test-run", "agent": agent, "mode": "build", "prompt": "Reply with only the word OK.",
            "timeout_s": TEST_RUN_SECONDS, **({"model": model} if model else {})}
    with tempfile.TemporaryDirectory(prefix="openax-test-") as out:
        try:
            meta = run_agent.run_one(spec, out)
        except OSError:
            return "launch_failed"
        except (AttributeError, TypeError, ValueError, KeyError):
            # A CLI can emit a trace the runner cannot decode.
            return "failed"
        folder = os.path.join(out, agent, "test-run")
        if not meta.get("error"):
            return None if read(os.path.join(folder, "answer.md")).strip() else "failed"
        if meta["error"] == "timed out":
            return "timeout"
        # Provider diagnostics may contain credentials. Only the classification leaves this probe.
        reason = said(read(os.path.join(folder, "raw.jsonl")))
        if OUT_OF_USAGE.search(reason):
            return "out_of_usage"
        return "signed_out" if SIGNED_OUT.search(reason) else "failed"


def local_check(harnesses: List[str], which: Callable[[str], Optional[str]] = shutil.which, run: Runner = _run,
                models: Optional[Dict[str, str]] = None, tester: Optional[Tester] = None) -> Dict[str, Any]:
    """Every installed agent runs on run_agent.py with its own login, which only a test prompt can check."""
    ready = [h for h in harnesses if which(BINARIES.get(h, h))]
    problems = [ask({"agent": h, "check": "installed", "status": "missing", "message": f"{BINARIES.get(h, h)} isn't on PATH"})
                for h in harnesses if h not in ready]
    if "pi" in ready and not pi_can_search(run):
        ready.remove("pi")
        problems.append(ask({"agent": "pi", "check": "extension", "status": "missing",
                             "message": "pi list doesn't show pi-web-access"}))
    untested = [] if tester else list(ready)
    if tester and ready:
        with cf.ThreadPoolExecutor(len(ready)) as pool:
            failed = dict(zip(ready, pool.map(lambda h: tester(h, (models or {}).get(h, "")), ready)))
        ready = [h for h in ready if failed[h] is None]
        for h, status in failed.items():
            if status is not None:
                problems.append(ask({"agent": h, "check": "local_test_run", "status": status}))
    return {"runner": "local" if ready else "none", "ready": ready, "runners": {h: "local" for h in ready},
            "isolation": "temp-folder", "problems": problems, **({"untested": untested} if untested else {})}


ORDER = ["claude-code", "codex", "opencode", "pi"]
OPTIONAL = {"opencode", "pi"}
LOGIN_NAMES = {"chatgpt": "ChatGPT login", "claude-subscription": "Claude login", "anthropic-key": "Anthropic API key",
               "openai-key": "OpenAI API key", "openrouter-key": "OpenRouter API key"}
NEEDS = {"claude-code": "Needs a Claude login or an Anthropic API key.",
         "codex": "Needs a ChatGPT login or an OpenAI API key.",
         "opencode": "Needs a ChatGPT login or an API key (not a Claude plan).",
         "pi": "Needs a ChatGPT login or an API key (not a Claude plan)."}
# Without the CLI there's no way to tell who is signed in, so say what each one runs on.
RUNS_ON = {"claude-code": "Runs on a Claude login or an Anthropic API key.",
           "codex": "Runs on a ChatGPT login or an OpenAI API key.",
           "opencode": "Runs on a ChatGPT login or an API key (not a Claude plan).",
           "pi": "Runs on a ChatGPT login or an API key (not a Claude plan)."}


def login_name(logins: List[str]) -> str:
    for login in ("chatgpt", "claude-subscription", "anthropic-key", "openai-key", "openrouter-key"):
        if login in logins:
            return LOGIN_NAMES[login]
    return "API key"


def choices(which: Callable[[str], Optional[str]] = shutil.which, run: Runner = _run) -> Dict[str, Any]:
    """The four agents for the question that picks which run: Claude Code and Codex recommended, OpenCode
    and Pi optional, each saying whether this machine is signed in to it."""
    by_harness: Optional[Dict[str, Any]] = None
    if which("lightsage"):
        try:
            listing = json.loads(run(["lightsage", "agents", "-o", "json"]).stdout)
        except (ValueError, subprocess.TimeoutExpired):
            listing = None
        if isinstance(listing, list):
            by_harness = {a.get("harness"): a for a in listing if isinstance(a, dict)}
    out = []
    for h in ORDER:
        found = (by_harness or {}).get(h) or {}
        if by_harness is None:
            text = RUNS_ON[h]
        elif found.get("signedIn"):
            text = f"Ready on your {login_name(found.get('logins') or [])}."
        else:
            text = NEEDS[h]
        optional = h in OPTIONAL
        out.append({"agent": h, "label": NAMES[h] + ("" if optional else " (recommended)"),
                    "description": ("Optional. " if optional else "") + text, "recommended": not optional})
    return {"choices": out}


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--agents", default="claude-code,codex",
                   help="harnesses, or harness:model agent IDs, comma-separated")
    p.add_argument("--test-run", action="store_true", help="also send each ready agent a one-line prompt (uses a little quota)")
    p.add_argument("--choose", action="store_true", help="list the agents to pick from, and whether each is signed in")
    p.add_argument("--local", nargs="?", const="", default=None, metavar="AGENTS",
                   help="run these agents (comma-separated; all if none given) on this machine, without the CLI or Docker")
    a = p.parse_args(argv)
    if a.choose:
        print(json.dumps(choices(), indent=2))
        return 0
    agents = [x.strip() for x in a.agents.split(",") if x.strip()]
    local = None if a.local is None else [x.strip() for x in a.local.split(",") if x.strip()]
    result = check(agents, test_run=a.test_run, local=local)
    print(json.dumps(result, indent=2))
    return 0 if result["ready"] and not result["problems"] else 3


if __name__ == "__main__":
    sys.exit(main())
