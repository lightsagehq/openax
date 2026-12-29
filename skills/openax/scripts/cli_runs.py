#!/usr/bin/env python3
"""Run the specs on several agents with the Lightsage CLI, and read its results into the run folder.

    python3 cli_runs.py config ax/runs/<date>/specs.json --brand ax/brand.json
    (cd ax/runs/<date> && <each command in `checks` config printed>)
    python3 cli_runs.py import ax/runs/<date>/.lightsage/runs/<session>

`config` writes a lightsage.yaml (JSON is valid YAML) with one prompt per answer
spec and one eval per eval spec (a build, or a docs eval in answer mode, which
runs in the CLI's container like any eval), and prints the command that runs
them, in `checks`. The CLI runs everything in a file on every agent it's given,
so agents with different specs get their own file (lightsage-2.yaml and so on).
It takes only specs the user approved (estimate_runs.py --approve). An agent without a model in brand.json is
named by its harness alone in `--agents`, so the CLI runs the default model
the user's login can run; lightsage.yaml itself takes only full agent IDs.
A spec's setup
commands become the eval's `setup`, which the CLI runs in the container before
the agent. A CLI too old for `setup` gets the config without those evals, and
`config` lists them under `needs_newer_cli`. An MCP eval the CLI can't take is
left out too, with the reason under `cant_run`: one bad eval stops the whole file.
`import` writes the same folders run_agent.py does: answer.md, trace.jsonl,
raw.jsonl, files/ and meta.json, plus cli.json with what the CLI captured and its
judge's verdicts, which check_results.py compares with step 5's grades.
files/ is setup.patch (what setup left) with diff.patch (what the agent changed) applied.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from typing import Any, Callable, Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import approval  # noqa: E402
from normalize_trace import COMMAND_STOPPED, PAGE_REFUSED, skill_event  # noqa: E402
from run_agent import ANSWER_ENDING, runner_for  # noqa: E402

IDS_FILE = "cli-ids.json"
WRITE_TOOLS = {"write", "edit", "multiedit", "create", "str_replace", "apply_patch", "notebookedit"}


def cli_id(spec_id: str) -> str:
    return re.sub(r"[^a-z0-9-]+", "-", spec_id.lower()).strip("-")


def agent_ids(brand: Dict[str, Any]) -> List[str]:
    """The agents the CLI runs: every agent whose runner isn't local."""
    models = brand.get("models") or {}
    return [f"{a}:{models[a]}" if models.get(a) else a for a in brand.get("agents", [])
            if runner_for(brand, a) == "cli"]


def by_agents(specs: List[Dict[str, Any]], brand: Dict[str, Any]) -> List[Tuple[List[str], List[Dict[str, Any]]]]:
    """The CLI's agents grouped by the specs they have, since a file runs everything in it on every agent."""
    groups: Dict[frozenset, List[str]] = {}
    for agent in brand.get("agents", []):
        ids = frozenset(s["id"] for s in specs if s["agent"] == agent)
        if ids and runner_for(brand, agent) == "cli":
            groups.setdefault(ids, []).append(agent)
    return [(agents, [s for s in specs if s["agent"] in agents]) for agents in groups.values()]


BEARER = re.compile(r"Bearer \$\{([A-Z_][A-Z0-9_]*)\}")


def mcp_entry(path: str) -> Tuple[Dict[str, Any], str]:
    """The eval's server as lightsage.yaml takes it, and why the CLI can't run it ("" when it can)."""
    with open(path) as f:
        servers = json.load(f).get("mcpServers", {})
    if len(servers) != 1:
        return {}, f"the CLI takes one MCP server per eval, and this one has {len(servers)}"
    name, server = next(iter(servers.items()))
    if server.get("url"):
        headers = server.get("headers") or {}
        token = BEARER.fullmatch(str(next(iter(headers.values()), "")))
        if server.get("type") == "sse" or [h.lower() for h in headers] != ["authorization"] or not token:
            return {}, "the CLI takes a remote MCP server only over HTTP, with an `Authorization: Bearer ${NAME}` header and no other"
        return {"name": name, "url": server["url"], "tokenEnv": token[1]}, ""
    entry: Dict[str, Any] = {"name": name, "command": shlex.join([server["command"], *server.get("args", [])])}
    env = server.get("env") or {}
    renamed = sorted(k for k, v in env.items() if v != f"${{{k}}}")
    if renamed:
        return {}, f"the CLI passes a variable under its own name, so {renamed[0]} must be ${{{renamed[0]}}}"
    if env:
        entry["env"] = sorted(env)
    return entry, ""


def criteria(ev: Dict[str, Any]) -> List[str]:
    """The eval's criteria for the CLI's judge. A fail criterion says what a pass means, so a pass is
    always good: with "Fail if it: ...", judges sometimes passed it because the run did the thing."""
    text = lambda c: c["text"] if isinstance(c, dict) else c  # noqa: E731
    return [text(c) for c in ev.get("criteria", [])] + [f"Pass only if it doesn't do this: {text(c)}" for c in ev.get("fail_criteria", [])]


def config(specs: List[Dict[str, Any]], brand: Dict[str, Any], evals: Optional[Dict[str, Any]] = None,
           base: str = ".") -> Dict[str, Any]:
    by_key = {e["key"]: e for e in (evals or {}).get("evals", [])}
    names = re.compile(r"\b(" + "|".join(re.escape(n) for n in [brand["name"], *brand.get("aliases", [])]) + r")\b", re.I)
    prompts, evals, ids = [], [], {}
    seen, secrets, cant_run = set(), set(), {}
    for s in specs:
        if s["id"] in seen:
            continue
        seen.add(s["id"])
        cid = cli_id(s["id"])
        ids[cid] = s["id"]
        if s["mode"] == "answer" and s["id"] not in by_key:
            prompts.append({"id": cid, "text": f"{s['prompt']}\n\n{ANSWER_ENDING}", "topic": s["id"].rsplit("-", 1)[0],
                            "branded": bool(names.search(s["prompt"]))})
            continue
        source = by_key.get(s["id"]) or by_key.get(s["id"].rsplit("-", 1)[0]) or {}
        prompt = f"{s['prompt']}\n\n{ANSWER_ENDING}" if s["mode"] == "answer" else s["prompt"]
        ev: Dict[str, Any] = {"id": cid, "name": source.get("name") or s["id"], "prompt": prompt, "kind": "custom",
                              "criteria": criteria(source) or ["Pass if it does what the prompt asks."]}
        if s.get("mcp_config"):
            entry, why = mcp_entry(os.path.join(base, s["mcp_config"]))
            if why:
                cant_run[s["id"]] = why
                continue
            ev["kind"], ev["mcp"] = "mcp", entry
            secrets.update(entry.get("env") or [], [entry["tokenEnv"]] if "tokenEnv" in entry else [])
        setup = (s.get("start") or {}).get("setup_commands") or []
        if setup:
            ev["setup"] = list(setup)
        evals.append(ev)
    timeouts = [s.get("timeout_s", 900) for s in specs]
    cfg = {
        "version": 1,
        "brand": {"name": brand["name"], "domain": brand["domain"], "aliases": brand.get("aliases", [])},
        "competitors": [{"name": c["name"], "domain": c["domain"]} if c.get("domain") else c["name"]
                        for c in brand.get("competitors", [])],
        "agents": [a for a in agent_ids(brand) if ":" in a],
        "samples": 1,
        "parallel": 2,
        "secrets": sorted(secrets),
        "prompts": prompts,
        "evals": evals,
    }
    return {"config": cfg, "ids": ids, "agents": agent_ids(brand), "timeout_min": max(timeouts or [900]) // 60,
            "cant_run": cant_run}


def check_command(config_name: str, agents: List[str], timeout_min: int) -> str:
    """`--agents` names every agent, harness alone for the CLI's default model, and wins over the file's list."""
    return (f"lightsage check --full --no-interactive -c {config_name} --timeout {timeout_min} "
            f"--agents {','.join(agents)}")


Validate = Callable[[str], Dict[str, Any]]


def _validate(path: str) -> Dict[str, Any]:
    res = subprocess.run(["lightsage", "validate", "-c", os.path.basename(path), "-o", "json"],
                         cwd=os.path.dirname(os.path.abspath(path)), capture_output=True, text=True, timeout=120)
    try:
        return json.loads(res.stdout)
    except ValueError:
        return {}


def without_unsupported_setup(cfg: Dict[str, Any], path: str, validate: Validate = _validate) -> List[str]:
    """Drops the evals with `setup` when this CLI rejects the key (0.13.0 and earlier); returns their ids."""
    if not any(ev.get("setup") for ev in cfg["evals"]):
        return []
    issues = validate(path).get("issues") or []
    if not any(i.get("message") == 'Unknown key "setup"' for i in issues):
        return []
    dropped = [ev["id"] for ev in cfg["evals"] if ev.get("setup")]
    cfg["evals"] = [ev for ev in cfg["evals"] if not ev.get("setup")]
    with open(path, "w") as f:
        json.dump(cfg, f, indent=2)
    return dropped


def apply_patch(patch: str, files: str) -> str:
    """Applies a CLI patch to files/; returns git's first error line, or "" when it applied."""
    if not (os.path.exists(patch) and os.path.getsize(patch)):
        return ""
    # The ceiling stops git from finding a repo above ax/, so paths stay relative to files/.
    applied = subprocess.run(["git", "apply", "--whitespace=nowarn", os.path.abspath(patch)], cwd=files, capture_output=True,
                             text=True, env={**os.environ, "GIT_CEILING_DIRECTORIES": os.path.dirname(files)})
    if applied.returncode == 0:
        return ""
    return ((applied.stderr or "").strip().splitlines() or ["git apply failed"])[0]


def trace(events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The CLI's transcript events, in the event format of normalize_trace.py."""
    out = []
    outputs = {e.get("callId"): e.get("output") or "" for e in events if e.get("type") == "tool_result"}
    failed = {e.get("callId") for e in events if e.get("type") == "tool_result" and e.get("isError")}
    for e in events:
        kind, base = e.get("type"), {"seq": e.get("seq")}
        skill = skill_event(e.get("name") or "", e.get("input")) if kind == "tool_call" else None
        if kind in ("web_search", "search"):
            out.append({**base, "type": "search", "query": e.get("query", "")})
        elif kind in ("web_fetch", "fetch"):
            # The CLI leaves `ok` out when a page failed, and calls Claude Code's 404s ok.
            refused = PAGE_REFUSED.match(outputs.get(e.get("callId"), ""))
            out.append({**base, "type": "fetch", "url": e.get("url", ""), "error": bool(refused) or not e.get("ok")})
        elif kind == "command":
            stopped = bool(e.get("timedOut")) or COMMAND_STOPPED in (e.get("output") or "")
            out.append({**base, "type": "command", "cmd": e.get("cmd", ""), "error": stopped or (e.get("exitCode") or 0) != 0})
        elif kind == "mcp_call":
            out.append({**base, "type": "tool_call", "server": e.get("server", ""), "tool": e.get("tool", ""), "args": e.get("args"),
                        "error": bool(e.get("isError"))})
        elif skill:
            out.append({**base, **skill, "error": e.get("callId") in failed})
        elif kind == "tool_call" and e.get("name") == "file_change":
            # Codex lists each file it changed.
            for change in (e.get("input") or {}).get("changes") or []:
                out.append({**base, "type": "file_write", "path": change.get("path", "")})
        elif kind == "tool_call" and (e.get("name") or "").lower() in WRITE_TOOLS:
            args = e.get("input") if isinstance(e.get("input"), dict) else {}
            path = args.get("file_path") or args.get("path") or args.get("filePath") or ""
            if not path and args.get("patchText"):
                path = ", ".join(re.findall(r"^\*\*\* (?:Add|Update) File: (.+)$", args["patchText"], re.M))
            out.append({**base, "type": "file_write", "path": path})
        elif kind == "message" and e.get("role", "assistant") == "assistant" and e.get("text"):
            out.append({**base, "type": "message", "text": e["text"]})
    return out


def plain_name(name: str) -> bool:
    """A single folder name: it can't reach outside the folder it's joined to."""
    return name not in ("", ".", "..") and not any(c in name for c in "/\\\0")


def import_run(run_dir: str, out: str, ids: Dict[str, str]) -> Optional[str]:
    with open(os.path.join(run_dir, "result.json")) as f:
        result = json.load(f)
    run = result["run"]
    harness, _, model = run["agent"].partition(":")
    spec_id = ids.get(run["itemId"], run["itemId"].upper())
    if run.get("sample"):
        spec_id += f"-s{run['sample'] + 1}"
    if not (plain_name(harness) and plain_name(spec_id)):
        raise ValueError(f"{run_dir}: its agent or item isn't a plain name ({run['agent']!r}, {run['itemId']!r})")
    dest = os.path.join(out, harness, spec_id)
    # A rerun replaces the earlier attempt, so its patch applies to an empty files/.
    shutil.rmtree(dest, ignore_errors=True)
    os.makedirs(os.path.join(dest, "files"))

    events, meta_line = [], {}
    raw = os.path.join(run_dir, "transcript.jsonl")
    if os.path.exists(raw):
        with open(raw) as f, open(os.path.join(dest, "raw.jsonl"), "w") as w:
            for line in f:
                w.write(line)
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if "meta" in e:
                    meta_line = e["meta"]
                else:
                    events.append(e)
    with open(os.path.join(dest, "trace.jsonl"), "w") as f:
        for e in trace(events):
            f.write(json.dumps(e) + "\n")
    final = next((e.get("text", "") for e in reversed(events) if e.get("type") == "final"), "")
    if not final:
        final = next((e.get("text", "") for e in reversed(events) if e.get("type") == "message"), "")
    with open(os.path.join(dest, "answer.md"), "w") as f:
        f.write(final)

    # What setup left first, then the agent's changes on top: files/ ends as the container's workspace did.
    files = os.path.abspath(os.path.join(dest, "files"))
    patch_error = ""
    for name in ("setup.patch", "diff.patch"):
        why = apply_patch(os.path.join(run_dir, name), files)
        if why:
            patch_error = f"its files didn't copy ({name}): {why}"
            break

    meta = {"id": spec_id, "agent": harness, "model": model, "runner": "lightsage-cli", "isolation": "docker",
            "status": result.get("status"), "exit_code": meta_line.get("exitCode"),
            "started_at": meta_line.get("startedAt"), "ended_at": meta_line.get("endedAt")}
    if meta_line.get("timedOut"):
        meta["error"] = "timed out"
    elif result.get("status") != "completed":
        meta["error"] = result.get("error") or f"status {result.get('status')}"
    elif meta_line.get("exitCode") not in (0, None):
        meta["error"] = f"exited with code {meta_line['exitCode']}"
    elif patch_error:
        meta["error"] = patch_error
    with open(os.path.join(dest, "meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    with open(os.path.join(dest, "cli.json"), "w") as f:
        json.dump({k: result.get(k) for k in ("capture", "findings", "workspaceFiles", "judgeVerdicts", "ruleVerdicts")}, f, indent=2)
    return dest


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("config", help="write lightsage.yaml from specs.json")
    c.add_argument("specs")
    c.add_argument("--brand", default="ax/brand.json")
    c.add_argument("--evals", default="ax/setup/evals.json")
    c.add_argument("--out", help="Default: lightsage.yaml next to specs.json")
    i = sub.add_parser("import", help="read a lightsage check session into the run folder")
    i.add_argument("session", help="ax/runs/<date>/.lightsage/runs/<session>")
    i.add_argument("--out", help="Default: the run folder the session is in")
    a = p.parse_args(argv)
    if a.cmd == "config" and not a.out:
        a.out = os.path.join(os.path.dirname(os.path.abspath(a.specs)), "lightsage.yaml")
    if a.cmd == "import" and not a.out:
        before, sep, _ = os.path.abspath(a.session).partition(os.sep + ".lightsage" + os.sep)
        if not sep:
            p.error("--out is needed when the session isn't under <run folder>/.lightsage/")
        a.out = before

    if a.cmd == "config":
        with open(a.specs) as f:
            specs = json.load(f)
        unapproved = approval.problem(a.specs, specs)
        if unapproved:
            print(unapproved, file=sys.stderr)
            return 1
        with open(a.brand) as f:
            brand = json.load(f)
        evals = None
        if os.path.exists(a.evals):
            with open(a.evals) as f:
                evals = json.load(f)
        checks, ids, dropped, cant_run = [], {}, set(), {}
        for n, (agents, own) in enumerate(by_agents(specs, brand), 1):
            r = config(own, dict(brand, agents=agents), evals)
            stem, ext = os.path.splitext(a.out)
            path = a.out if n == 1 else f"{stem}-{n}{ext}"
            with open(path, "w") as f:
                json.dump(r["config"], f, indent=2)
            ids.update(r["ids"])
            cant_run.update(r["cant_run"])
            if shutil.which("lightsage"):
                dropped.update(r["ids"][d] for d in without_unsupported_setup(r["config"], path))
            prompts, evs = len(r["config"]["prompts"]), len(r["config"]["evals"])
            if prompts + evs:
                checks.append({"config": path, "agents": r["agents"], "prompts": prompts, "evals": evs,
                               "timeout_min": r["timeout_min"],
                               "command": check_command(os.path.basename(path), r["agents"], r["timeout_min"])})
        with open(os.path.join(os.path.dirname(os.path.abspath(a.out)), IDS_FILE), "w") as f:
            json.dump(ids, f, indent=2)
        summary: Dict[str, Any] = {"checks": checks}
        if cant_run:
            summary["cant_run"] = cant_run
        if dropped:
            summary["needs_newer_cli"] = sorted(dropped)
            summary["fix"] = ("This Lightsage CLI can't run setup commands, which need a version newer than 0.13.0: "
                              "run `brew upgrade lightsage` (or the CLI's install script again, if it wasn't installed "
                              "with Homebrew), then config again")
        print(json.dumps(summary, indent=2))
        return 0

    ids_path = os.path.join(a.out, IDS_FILE)
    ids = json.load(open(ids_path)) if os.path.exists(ids_path) else {}
    results = os.path.join(a.session, "results")
    try:
        done = [import_run(os.path.join(results, d), a.out, ids) for d in sorted(os.listdir(results))
                if os.path.exists(os.path.join(results, d, "result.json"))]
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    print(json.dumps({"imported": len(done), "folders": done}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
