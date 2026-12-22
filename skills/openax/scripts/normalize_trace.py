#!/usr/bin/env python3
"""Turn a coding agent's raw output into one trace format.

    python3 normalize_trace.py <claude|codex|opencode|pi> raw.jsonl <run folder>

Writes <run folder>/trace.jsonl (one event per line) and answer.md, and
prints a JSON summary. Events:

    {"t": 1.2, "type": "search",     "query": "..."}
    {"t": 2.0, "type": "fetch",      "url": "...", "error": false}
    {"t": 3.1, "type": "command",    "cmd": "...", "error": false}
    {"t": 3.9, "type": "tool_call",  "tool": "...", "server": "...", "args": {...}, "error": false}
    {"t": 4.2, "type": "skill",      "name": "...", "error": false}
    {"t": 4.4, "type": "file_write", "path": "..."}
    {"t": 5.0, "type": "message",    "text": "..."}

`t` is seconds since the first event, or null when the agent gives no time.
One reader per agent: claude, codex, opencode and pi. Codex has no tool for
skills: it reads SKILL.md with a command.
"""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime
from typing import Any, Iterable, Optional

WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
SKIP_TOOLS = {"ToolSearch", "TodoWrite", "Read", "Glob", "Grep", "LS"}
# Claude Code's WebFetch reports a 404 as a normal result with this text, not as an error.
PAGE_REFUSED = re.compile(r"The server returned HTTP [45]\d\d\b")
# OpenCode gives a command it stopped the exit code 0.
COMMAND_STOPPED = "shell tool terminated command after exceeding timeout"
SKILL_FILE = re.compile(r"([^/\\]+)[/\\]SKILL\.md$")


def text_of(content: Any) -> str:
    if isinstance(content, list):
        return "\n".join(b.get("text") or "" for b in content if isinstance(b, dict))
    return content if isinstance(content, str) else ""


def _time(stamp: Optional[str]) -> Optional[float]:
    if not stamp:
        return None
    try:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def skill_event(tool: str, args: Any) -> Optional[dict[str, Any]]:
    """Claude Code and OpenCode load a skill with a tool; Pi reads its SKILL.md."""
    args = args if isinstance(args, dict) else {}
    name = None
    if tool.lower() == "skill":
        name = args.get("skill") or args.get("name") or ""
    elif tool.lower() == "read":
        found = SKILL_FILE.search(args.get("file_path") or args.get("filePath") or args.get("path") or "")
        name = found and found.group(1)
    return None if name is None else {"type": "skill", "name": name, "error": False}


def _event(tool: str, args: dict[str, Any]) -> Optional[dict[str, Any]]:
    skill = skill_event(tool, args)
    if skill:
        return skill
    if tool in SKIP_TOOLS:
        return None
    if tool == "WebSearch":
        return {"type": "search", "query": args.get("query", "")}
    if tool == "WebFetch":
        return {"type": "fetch", "url": args.get("url", "")}
    if tool == "Bash":
        return {"type": "command", "cmd": args.get("command", "")}
    if tool in WRITE_TOOLS:
        return {"type": "file_write", "path": args.get("file_path") or args.get("notebook_path", "")}
    if tool.startswith("mcp__"):
        _, server, name = (tool.split("__", 2) + ["", ""])[:3]
        return {"type": "tool_call", "server": server, "tool": name, "args": args}
    return {"type": "tool_call", "tool": tool, "args": args}


def read_claude(lines: list[str]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    events: list[dict[str, Any]] = []
    by_id: dict[str, dict[str, Any]] = {}
    summary: dict[str, Any] = {"answer": "", "model": None, "error": False}
    start: Optional[float] = None
    for line in lines:
        try:
            item = json.loads(line)
        except ValueError:
            continue
        kind = item.get("type")
        if kind == "system" and item.get("subtype") == "init":
            summary["model"] = item.get("model")
        elif kind == "result":
            summary.update(
                answer=item.get("result") or "",
                error=bool(item.get("is_error")),
                duration_ms=item.get("duration_ms"),
                turns=item.get("num_turns"),
            )
        if kind not in ("assistant", "user"):
            continue
        now = _time(item.get("timestamp"))
        if now is not None and start is None:
            start = now
        t = round(now - start, 1) if now is not None and start is not None else None
        content = item.get("message", {}).get("content")
        for block in content if isinstance(content, list) else []:
            btype = block.get("type")
            if btype == "tool_use":
                event = _event(block.get("name", ""), block.get("input") or {})
                if event:
                    event = {"t": t, **event}
                    if event["type"] in ("fetch", "command", "tool_call", "skill"):
                        event["error"] = False
                    events.append(event)
                    by_id[block.get("id", "")] = event
            elif btype == "tool_result":
                event = by_id.get(block.get("tool_use_id", ""))
                if event is not None and "error" in event:
                    refused = event["type"] == "fetch" and PAGE_REFUSED.match(text_of(block.get("content")))
                    event["error"] = bool(block.get("is_error") or refused)
            elif btype == "text" and kind == "assistant" and block.get("text", "").strip():
                events.append({"t": t, "type": "message", "text": block["text"]})
    summary["events"] = len(events)
    return events, summary


def _parse(lines: list[str]) -> list[dict[str, Any]]:
    items = []
    for line in lines:
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if isinstance(item, dict):
            items.append(item)
    return items


def _tool(name: str, args: dict[str, Any], servers: Iterable[str] = ()) -> Optional[dict[str, Any]]:
    """Codex, OpenCode and Pi name their tools in lower case."""
    lower = name.lower()
    skill = skill_event(name, args)
    if skill:
        return skill
    if lower in ("bash", "shell"):
        return {"type": "command", "cmd": args.get("command", ""), "error": False}
    if lower in ("websearch", "web_search"):
        return {"type": "search", "query": args.get("query") or "; ".join(args.get("queries") or [])}
    if lower in ("webfetch", "web_fetch", "fetch", "fetch_content"):
        url = args.get("url") or (args.get("urls") or [""])[0]
        return {"type": "fetch", "url": url, "error": False}
    if lower in ("patch", "apply_patch") and args.get("patchText"):
        paths = re.findall(r"^\*\*\* (?:Add|Update) File: (.+)$", args["patchText"], re.M)
        return {"type": "file_write", "path": ", ".join(paths)}
    if lower in ("write", "edit", "multiedit", "patch", "apply_patch"):
        return {"type": "file_write", "path": args.get("filePath") or args.get("path") or args.get("file_path", "")}
    if lower in ("read", "glob", "grep", "list", "ls", "todowrite", "todoread", "get_search_content"):
        return None
    # OpenCode names an MCP tool <server>_<tool>. The longest match wins: one server's name can start another's.
    for server in sorted(servers, key=len, reverse=True):
        prefix = re.sub(r"[^A-Za-z0-9_-]", "_", server) + "_"
        if name.startswith(prefix):
            return {"type": "tool_call", "server": server, "tool": name[len(prefix):], "args": args, "error": False}
    return {"type": "tool_call", "tool": name, "args": args, "error": False}


def read_codex(lines: list[str]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    events: list[dict[str, Any]] = []
    summary: dict[str, Any] = {"answer": "", "model": None, "error": False}
    pending_error = False
    for item_event in _parse(lines):
        kind = item_event.get("type")
        if kind == "error":
            # Codex can reconnect and finish the turn after an error event.
            pending_error = True
            continue
        if kind == "turn.completed":
            pending_error = False
            continue
        if kind == "turn.failed":
            summary["error"] = True
            continue
        if kind != "item.completed":
            continue
        item = item_event.get("item") or {}
        itype = item.get("type")
        failed = item.get("status") in ("failed", "declined")
        if itype == "agent_message" and (item.get("text") or "").strip():
            summary["answer"] = item["text"]
            events.append({"t": None, "type": "message", "text": item["text"]})
        elif itype == "command_execution":
            if "bwrap:" in (item.get("aggregated_output") or ""):
                summary["error"] = "Codex's sandbox can't start on this machine; run Codex through the Lightsage CLI"
            events.append({"t": None, "type": "command", "cmd": item.get("command", ""),
                           "error": failed or bool(item.get("exit_code"))})
        elif itype == "web_search":
            action = item.get("action") or {}
            if action.get("url") and action.get("type") in ("open_page", "find_in_page"):
                # Codex completes a page it couldn't open with this title in place of the page's own.
                titles = {r.get("title") for r in item.get("results") or []}
                events.append({"t": None, "type": "fetch", "url": action["url"], "error": failed or titles == {"Internal Error"}})
            elif action.get("type") != "find_in_page":  # finding text in an open page isn't a search
                events.append({"t": None, "type": "search", "query": item.get("query") or action.get("query", "")})
        elif itype == "file_change":
            for change in item.get("changes") or []:
                events.append({"t": None, "type": "file_write", "path": change.get("path", "")})
        elif itype == "mcp_tool_call":
            result = item.get("result") or {}
            events.append({"t": None, "type": "tool_call", "server": item.get("server", ""),
                           "tool": item.get("tool", ""), "args": item.get("arguments") or {},
                           "error": bool(failed or item.get("error") or result.get("isError"))})
    summary["error"] = summary["error"] or pending_error
    summary["events"] = len(events)
    return events, summary


def read_opencode(lines: list[str], servers: Iterable[str] = ()) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    events: list[dict[str, Any]] = []
    summary: dict[str, Any] = {"answer": "", "model": None, "error": False}
    start: Optional[float] = None
    for item in _parse(lines):
        stamp = item.get("timestamp")
        if isinstance(stamp, (int, float)) and start is None:
            start = stamp
        t = round((stamp - start) / 1000, 1) if isinstance(stamp, (int, float)) and start is not None else None
        part = item.get("part") or {}
        if item.get("type") == "error":
            summary["error"] = True
        elif item.get("type") == "text" and (part.get("text") or "").strip() and not part.get("synthetic"):
            summary["answer"] = part["text"]
            events.append({"t": t, "type": "message", "text": part["text"]})
        elif item.get("type") == "tool_use":
            state = part.get("state") or {}
            event = _tool(part.get("tool", ""), state.get("input") or {}, servers)
            if event:
                if "error" in event:
                    exit_code = (state.get("metadata") or {}).get("exit")
                    stopped = event["type"] == "command" and COMMAND_STOPPED in str(state.get("output") or "")
                    event["error"] = state.get("status") == "error" or bool(exit_code) or stopped
                events.append({"t": t, **event})
    summary["events"] = len(events)
    return events, summary


def read_pi(lines: list[str]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    events: list[dict[str, Any]] = []
    calls: dict[str, dict[str, Any]] = {}
    summary: dict[str, Any] = {"answer": "", "model": None, "error": False}
    for item in _parse(lines):
        kind = item.get("type")
        if kind == "tool_execution_start":
            event = _tool(item.get("toolName", ""), item.get("args") or {})
            if event:
                events.append({"t": None, **event})
                calls[item.get("toolCallId", "")] = events[-1]
        elif kind == "tool_execution_end" and item.get("isError"):
            event = calls.get(item.get("toolCallId", ""))
            if event is not None and "error" in event:
                event["error"] = True
        elif kind == "message_end":
            message = item.get("message") or {}
            if message.get("role") != "assistant":
                continue
            summary["model"] = message.get("model") or summary["model"]
            if message.get("stopReason") in ("error", "aborted"):
                summary["error"] = True
            for block in message.get("content") or []:
                if block.get("type") == "text" and (block.get("text") or "").strip():
                    summary["answer"] = block["text"]
                    events.append({"t": None, "type": "message", "text": block["text"]})
        elif kind == "error":
            summary["error"] = True
    summary["events"] = len(events)
    return events, summary


READERS = {"claude": read_claude, "codex": read_codex, "opencode": read_opencode, "pi": read_pi}


def normalize(runner: str, raw_path: str, out_dir: str, servers: Iterable[str] = ()) -> dict[str, Any]:
    """`servers` are the run's MCP servers; OpenCode's output doesn't say which part of a tool's name is the server."""
    with open(raw_path, encoding="utf-8", errors="replace") as fh:
        lines = fh.read().splitlines()
    events, summary = read_opencode(lines, servers) if runner == "opencode" else READERS[runner](lines)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "trace.jsonl"), "w", encoding="utf-8") as fh:
        for event in events:
            fh.write(json.dumps(event) + "\n")
    with open(os.path.join(out_dir, "answer.md"), "w", encoding="utf-8") as fh:
        fh.write(summary.pop("answer") + "\n")
    return summary


def main(argv: Optional[list[str]] = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 3 or args[0] not in READERS:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    print(json.dumps(normalize(*args)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
