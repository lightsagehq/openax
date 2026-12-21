#!/usr/bin/env python3
"""Write a run's specs.json from brand.json, prompts.json and the evals picked to run.

    python3 make_specs.py ax [--only QS-02] [--timeout 900]

Writes into a new ax/runs/<date>/, or the newest one that hasn't run yet.
--only limits it to these ids, for a rerun.

One spec per agent for each Agent Preference prompt (`AP-01-1`, `AP-01-2`),
each plain prompt (`P-01` in file order) and each eval marked `"run": true`
(its key, first prompt and start). Evals on a surface in ANSWER_SURFACES (docs)
run in answer mode, searching and fetching only; every other eval is a build. An item runs on its own `agents` that are
in brand.json, or on every agent in brand.json when it names none, with each
agent's model from `models`. An eval with `mcps` gets an MCP config file in
the run folder's mcp/<key>.json, its secrets still written as ${NAME}.

The same files always give the same specs. Prints how many specs per mode.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from typing import Any, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import approval  # noqa: E402
import quick_check  # noqa: E402

TIMEOUT_S = 900
# Surfaces whose evals ask a question the docs answer: search and fetch only.
ANSWER_SURFACES = {"docs"}
RUN_NAME = re.compile(r"\d{4}-\d{2}-\d{2}(-\d+)?")


def _load(path: str) -> dict[str, Any]:
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def mcp_config(servers: list[dict[str, Any]]) -> dict[str, Any]:
    out = {}
    for server in servers:
        entry = {k: server[k] for k in ("type", "url", "command", "args", "headers", "env") if server.get(k)}
        out[server["name"]] = entry
    return {"mcpServers": out}


def run_folder(ax: str, today: Optional[str] = None) -> str:
    """The newest run folder nothing has run in yet, or a new one named after today."""
    runs = os.path.join(ax, "runs")
    names = sorted(n for n in (os.listdir(runs) if os.path.isdir(runs) else []) if RUN_NAME.fullmatch(n))
    for name in reversed(names):
        path = os.path.join(runs, name)
        if os.path.isdir(path) and not has_runs(path) and not os.path.isfile(os.path.join(path, "report.md")):
            return path
    today = today or time.strftime("%Y-%m-%d")
    name, n = today, 1
    while name in names:
        n += 1
        name = f"{today}-{n}"
    return os.path.join(runs, name)


def has_runs(run_dir: str) -> bool:
    """Whether any run in this folder has started (written its meta.json)."""
    return any("meta.json" in files for _root, _dirs, files in os.walk(run_dir))


def make(ax: str, run_dir: str, timeout_s: int = TIMEOUT_S,
         only: Optional[list[str]] = None) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """The specs, and the MCP config files to write (path under the run folder -> content)."""
    brand = _load(os.path.join(ax, "brand.json"))
    quick = brand.get("check_mode") == "quick"
    setup = {} if quick else _load(os.path.join(ax, "setup", "prompts.json"))
    evals = _load(os.path.join(ax, "setup", "evals.json"))
    agents = list(brand.get("agents") or ["claude-code"])
    models = brand.get("models") or {}

    def on(item: dict[str, Any]) -> list[str]:
        named = [a for a in item.get("agents") or [] if a in agents]
        return named if item.get("agents") else agents

    def spec(spec_id: str, agent: str, mode: str, prompt: str, **extra: Any) -> dict[str, Any]:
        out = {"id": spec_id, "agent": agent, "mode": mode, "prompt": prompt}
        if models.get(agent):
            out["model"] = models[agent]
        out.update(extra)
        return out

    specs: list[dict[str, Any]] = []
    files: dict[str, dict[str, Any]] = {}
    for ap in setup.get("agent_preference_evals") or []:
        for n, prompt in enumerate(ap.get("prompts") or [], 1):
            specs += [spec(f"{ap['key']}-{n}", agent, "answer", prompt) for agent in on(ap)]
    for n, prompt in enumerate(setup.get("prompts") or [], 1):
        specs += [spec(f"P-{n:02}", agent, "answer", prompt["text"]) for agent in agents]
    for ev in evals.get("evals") or []:
        if ev.get("run") is not True or not ev.get("prompts"):
            continue
        if ev.get("surface") in ANSWER_SURFACES:
            specs += [spec(ev["key"], agent, "answer", ev["prompts"][0], timeout_s=timeout_s) for agent in on(ev)]
            continue
        config = None
        if ev.get("mcps"):
            config = os.path.join("mcp", f"{ev['key']}.json")
            files[config] = mcp_config(ev["mcps"])
        start = {"setup_commands": list((ev.get("start") or {}).get("setup_commands") or [])}
        specs += [spec(ev["key"], agent, "build", ev["prompts"][0], start=start,
                       mcp_config=os.path.join(run_dir, config) if config else None, timeout_s=timeout_s)
                  for agent in on(ev)]
    if only:
        specs = [s for s in specs if s["id"] in only or s["id"].rsplit("-", 1)[0] in only]
        files = {rel: c for rel, c in files.items() if any(s.get("mcp_config", "").endswith(rel) for s in specs if s.get("mcp_config"))}
    if quick:
        errors = quick_check.spec_errors(brand, evals, specs)
        if errors:
            raise ValueError(" ".join(errors))
    return specs, files


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ax", help="The ax/ folder")
    parser.add_argument("--only", action="append", help="Keep only this id's specs (repeatable)")
    parser.add_argument("--timeout", type=int, default=TIMEOUT_S, help="Seconds per build run")
    args = parser.parse_args(argv)
    runs = run_folder(args.ax)
    out = os.path.join(runs, "specs.json")
    try:
        specs, files = make(args.ax, runs, args.timeout, args.only)
    except ValueError as exc:
        parser.error(str(exc))
    for rel, content in files.items():
        os.makedirs(os.path.dirname(os.path.join(runs, rel)), exist_ok=True)
        with open(os.path.join(runs, rel), "w", encoding="utf-8") as fh:
            json.dump(content, fh, indent=2)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    only_path = os.path.join(runs, approval.ONLY)
    if args.only:
        with open(only_path, "w", encoding="utf-8") as fh:
            json.dump(sorted(set(args.only)), fh)
    elif os.path.exists(only_path):
        os.remove(only_path)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(specs, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    modes = {m: sum(s["mode"] == m for s in specs) for m in ("answer", "build")}
    print(json.dumps({"run": runs, "specs": out, "answer": modes["answer"], "build": modes["build"],
                      "mcp_configs": sorted(files)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
