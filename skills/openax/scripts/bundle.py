#!/usr/bin/env python3
"""Build and check ax/lightsage-bundle.json, the file Lightsage imports.

    python3 bundle.py build ax --out ax/lightsage-bundle.json
    python3 bundle.py check ax/lightsage-bundle.json

`build` merges ax/brand.json, ax/setup/prompts.json, ax/setup/evals.json and
ax/tasks.json into one bundle, keeps only the fields Lightsage imports, and
checks it. Every bundle gets a new id, so each run's bundle is its own
import; Lightsage adds only what the workspace does not have yet. A docs
eval's `covers` become the paths of those operations' docs pages, which is
how Lightsage ties the eval to the pages it tests. Skills evals lose their
`covers`: Lightsage takes none on that surface.

`build` also refuses the errors check_evals.py (offline) and check_prompts.py
report in ax/setup. `check` reports every problem with its path, such as
`evals[QS-02].agents: unknown agent "gemini"`. Exit 1 on any problem.

The format is in schema/bundle.v1.json, with schema/example.bundle.json.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Optional
from urllib import parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_evals  # noqa: E402
import check_prompts  # noqa: E402
from run_agent import runner_for  # noqa: E402

SCHEMA = "openax.bundle/v1"
VERSION = "0.2.2"
MAX_BYTES = 256 * 1024
DOMAIN = re.compile(r"[a-z0-9.-]+\.[a-z]{2,}")
MAX_PAGE_PATH = 500
AGENTS = {"claude-code", "codex", "opencode", "pi", "cursor", "github-copilot", "antigravity"}
SURFACES = {"custom", "api", "sdk", "cli", "mcp", "skills", "docs"}
ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
MCP_TYPES = {"http", "sse", "stdio"}
TASK_TYPES = {"Create", "Refresh", "Win back", "Outreach", "Community", "Docs", "Redirect"}
ACTION_TYPES = {"agent_discovery", "agent_preference", "agent_usability"}
EFFORTS = {"Low", "Medium", "High"}
PRIORITIES = {"urgent", "high", "medium", "low"}
EVIDENCE_KINDS = {"site_check", "run", "other"}
LIMITS = {"competitors": 10, "topics": 10, "prompts": 50, "agent_preference_evals": 20, "evals": 60, "tasks": 30}
SECRET_REF = re.compile(r"\$\{[A-Z][A-Z0-9_]*\}")
SECRET = re.compile(
    r"(sk-[A-Za-z0-9_-]{16,}|sk_(live|test)_[A-Za-z0-9]{10,}|re_[A-Za-z0-9_]{20,}|ghp_[A-Za-z0-9]{20,}"
    r"|xox[abp]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|Bearer\s+[A-Za-z0-9._-]{16,})"
)

# Fields kept per item; anything else in the ax/ files stays local.
KEEP = {
    "brand": ["name", "domain", "docs_url", "description", "surfaces"],
    "competitors": ["name", "domain"],
    "topics": ["key", "name"],
    "prompts": ["text", "topic"],
    "agent_preference_evals": ["key", "competitor", "prompts", "agents"],
    "evals": ["key", "id", "name", "surface", "covers", "prompts", "criteria", "fail_criteria", "agents",
              "start", "clis", "mcps", "tags"],
    "tasks": ["key", "title", "why", "next_action", "target_url", "task_type", "action_type",
              "effort", "priority", "evidence", "fix_draft"],
}


def _load(path: str) -> dict[str, Any]:
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def setup_problems(ax: str) -> list[str]:
    """The errors check_evals.py (offline) and check_prompts.py find in ax/setup."""
    evals = _load(os.path.join(ax, "setup", "evals.json"))
    brand = _load(os.path.join(ax, "brand.json"))
    prompts = {} if brand.get("check_mode") == "quick" else _load(os.path.join(ax, "setup", "prompts.json"))
    found = check_evals.check(evals, offline=True) if evals else []
    if prompts:
        found += check_prompts.check(prompts, brand)
    return [f"setup: {key}: {msg}" for level, key, msg in found if level == "error"]


def _keep(kind: str, item: dict[str, Any]) -> dict[str, Any]:
    return {k: item[k] for k in KEEP[kind] if k in item}


def _criteria(items: list[dict[str, Any]]) -> list[dict[str, str]]:
    return [{"text": c.get("text", ""), "source": c.get("source", "")} for c in items or []]


def docs_pages(evals: dict[str, Any]) -> dict[str, str]:
    """Each docs operation's name and the path of its docs page."""
    pages = {}
    for op in (evals.get("operations") or {}).get("docs") or []:
        url = parse.urlsplit(str(op.get("source") or "") if isinstance(op, dict) else "")
        if url.scheme in ("http", "https") and url.netloc:
            pages[str(op.get("name")).strip()] = url.path.rstrip("/") or "/"
    return pages


def build(ax: str) -> dict[str, Any]:
    brand = _load(os.path.join(ax, "brand.json"))
    setup = {} if brand.get("check_mode") == "quick" else _load(os.path.join(ax, "setup", "prompts.json"))
    evals = _load(os.path.join(ax, "setup", "evals.json"))
    tasks = _load(os.path.join(ax, "tasks.json"))

    pages = docs_pages(evals)
    eval_items = []
    for ev in evals.get("evals") or []:
        item = _keep("evals", ev)
        if ev.get("surface") == "docs" and ev.get("covers"):
            names = [str(c).strip() for c in ev["covers"]]
            item["covers"] = list(dict.fromkeys(pages.get(name, name) for name in names))
        elif ev.get("surface") == "skills":
            item.pop("covers", None)
        item["criteria"] = _criteria(ev.get("criteria"))
        item["fail_criteria"] = _criteria(ev.get("fail_criteria"))
        start = ev.get("start") or {}
        item["start"] = {"setup_commands": start.get("setup_commands") or []}
        eval_items.append(item)

    return {
        "schema": SCHEMA,
        "bundle_id": str(uuid.uuid4()),
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generator": {"name": "openax", "version": VERSION, "runner": ",".join(sorted({runner_for(brand, a) for a in brand.get("agents") or []})) or "cli"},
        "brand": _keep("brand", brand),
        "competitors": [_keep("competitors", c) for c in brand.get("competitors") or []],
        "topics": [_keep("topics", t) for t in setup.get("topics") or []],
        "prompts": [_keep("prompts", p) for p in setup.get("prompts") or []],
        "agent_preference_evals": [_keep("agent_preference_evals", a) for a in setup.get("agent_preference_evals") or []],
        "evals": eval_items,
        "tasks": [_keep("tasks", t) for t in tasks.get("tasks") or []],
    }


def _strings(value: Any, path: str):
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from _strings(v, f"{path}.{k}")
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from _strings(v, f"{path}[{i}]")


def check(bundle: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    add = problems.append

    if bundle.get("schema") != SCHEMA:
        add(f"schema: must be {SCHEMA}")
    try:
        uuid.UUID(str(bundle.get("bundle_id")))
    except ValueError:
        add("bundle_id: must be a UUID")
    if len(json.dumps(bundle).encode()) > MAX_BYTES:
        add(f"bundle: over {MAX_BYTES // 1024} KB")

    brand = bundle.get("brand") or {}
    if not brand.get("name"):
        add("brand.name: missing")
    domain = brand.get("domain") or ""
    if not DOMAIN.fullmatch(domain):
        add("brand.domain: must be a bare domain such as acme.dev")

    for kind, limit in LIMITS.items():
        if len(bundle.get(kind) or []) > limit:
            add(f"{kind}: more than {limit}")

    competitors = {c.get("domain") for c in bundle.get("competitors") or []}
    for c in bundle.get("competitors") or []:
        if not c.get("name") or not c.get("domain"):
            add(f"competitors[{c.get('domain') or c.get('name')}]: needs a name and a domain")
        elif not DOMAIN.fullmatch(c["domain"]):
            add(f"competitors[{c['domain']}].domain: must be a bare domain such as acme.dev, with no path")

    topics = {t.get("key") for t in bundle.get("topics") or []}
    for i, p in enumerate(bundle.get("prompts") or []):
        if not (p.get("text") or "").strip():
            add(f"prompts[{i}].text: empty")
        if p.get("topic") not in topics:
            add(f"prompts[{i}].topic: no topic with key {p.get('topic')!r}")

    def agents(where: str, values: Any) -> None:
        for agent in values or []:
            if agent not in AGENTS:
                add(f"{where}.agents: unknown agent {agent!r}")

    def prompts(where: str, values: Any) -> None:
        values = values or []
        if not 1 <= len(values) <= 20 or not all(str(v).strip() for v in values):
            add(f"{where}.prompts: needs 1 to 20 prompts, none empty")

    def unique_keys(kind: str) -> None:
        keys = [x.get("key") for x in bundle.get(kind) or []]
        for key in sorted({k for k in keys if keys.count(k) > 1 or not k}, key=str):
            add(f"{kind}[{key}]: missing or duplicate key")

    for kind in ("agent_preference_evals", "evals", "tasks"):
        unique_keys(kind)

    ids = [ev["id"] for ev in bundle.get("evals") or [] if "id" in ev]
    for value in sorted({str(i) for i in ids if ids.count(i) > 1 or not ID.match(str(i))}):
        add(f"evals[{value}]: an id must be unique, and letters, digits, _ or - up to 64")

    for ap in bundle.get("agent_preference_evals") or []:
        where = f"agent_preference_evals[{ap.get('key')}]"
        if ap.get("competitor") not in competitors:
            add(f"{where}.competitor: {ap.get('competitor')!r} is not in competitors")
        prompts(where, ap.get("prompts"))
        agents(where, ap.get("agents"))

    for ev in bundle.get("evals") or []:
        where = f"evals[{ev.get('key')}]"
        if not 1 <= len(ev.get("name") or "") <= 160:
            add(f"{where}.name: needs 1 to 160 characters")
        if ev.get("surface") not in SURFACES:
            add(f"{where}.surface: must be one of {', '.join(sorted(SURFACES))}")
        if ev.get("surface") == "docs":
            for page in ev.get("covers") or []:
                if not str(page).startswith("/") or len(str(page)) > MAX_PAGE_PATH:
                    add(f"{where}.covers: {str(page)[:80]!r} is not a docs page path starting with /; "
                        "give that operation its docs page in operations.docs")
        if ev.get("surface") == "skills" and ev.get("covers"):
            add(f"{where}.covers: Lightsage takes none on a skills eval")
        prompts(where, ev.get("prompts"))
        agents(where, ev.get("agents"))
        judges = (ev.get("criteria") or []) + (ev.get("fail_criteria") or [])
        if not ev.get("criteria"):
            add(f"{where}.criteria: needs at least one")
        if len(judges) > 20:
            add(f"{where}: more than 20 criteria and fail criteria")
        for c in judges:
            if not (c.get("text") or "").strip() or not str(c.get("source", "")).startswith(("http://", "https://")):
                add(f"{where}.criteria: each needs text and a source URL")
                break
        if len((ev.get("start") or {}).get("setup_commands") or []) > 20:
            add(f"{where}.start.setup_commands: more than 20")
        for m in ev.get("mcps") or []:
            if m.get("type") not in MCP_TYPES:
                add(f"{where}.mcps[{m.get('name')}].type: must be http, sse or stdio")
            values = list((m.get("headers") or {}).values()) + list((m.get("env") or {}).values())
            if any(not SECRET_REF.search(str(v)) for v in values):
                add(f"{where}.mcps[{m.get('name')}]: header and env values must reference a secret as ${{NAME}}")

    for t in bundle.get("tasks") or []:
        where = f"tasks[{t.get('key')}]"
        if not 1 <= len(t.get("title") or "") <= 200:
            add(f"{where}.title: needs 1 to 200 characters")
        for field, allowed in (("task_type", TASK_TYPES), ("action_type", ACTION_TYPES),
                               ("effort", EFFORTS), ("priority", PRIORITIES)):
            if field in t and t[field] not in allowed:
                add(f"{where}.{field}: must be one of {', '.join(sorted(allowed))}")
        for e in t.get("evidence") or []:
            if e.get("kind") not in EVIDENCE_KINDS or len(e.get("summary") or "") > 300:
                add(f"{where}.evidence: each needs a kind ({', '.join(sorted(EVIDENCE_KINDS))}) and a summary under 300 characters")
                break

    for path, text in _strings(bundle, "bundle"):
        if SECRET.search(text):
            add(f"{path[len('bundle.'):]}: looks like a secret; remove it")
    return problems


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("ax", help="The ax/ folder")
    b.add_argument("--out", default="ax/lightsage-bundle.json")
    c = sub.add_parser("check")
    c.add_argument("bundle")
    args = parser.parse_args(argv)

    if args.cmd == "build":
        bundle = build(args.ax)
        problems = setup_problems(args.ax) + check(bundle)
    else:
        with open(args.bundle, encoding="utf-8") as fh:
            bundle = json.load(fh)
        problems = check(bundle)
    counts = ", ".join(f"{len(bundle.get(k) or [])} {k.replace('_', ' ')}" for k in LIMITS)
    if problems:
        print(f"{len(problems)} problems ({counts}):")
        for p in problems:
            print(f"  {p}")
        return 1
    if args.cmd == "build":
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(bundle, fh, indent=2)
        print(f"Wrote {args.out}: {counts}.")
    else:
        print(f"OK: {counts}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
