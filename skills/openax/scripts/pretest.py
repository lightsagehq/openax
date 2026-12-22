#!/usr/bin/env python3
"""Try the evals before anyone runs them: does the setup work, and do they need the docs?

    python3 pretest.py setup ax
    python3 pretest.py answer ax [--agent claude-code] [--model <id>] [--only WF-02]
    python3 pretest.py grade ax grades.json [--known-good]
    python3 pretest.py check ax

`setup` runs each eval's setup commands in a new temp folder on this machine
and saves what they wrote. It doesn't run a command that installs outside the
folder (`npm install -g`, `brew`, `curl ... | sh`): it lists those as skipped.

`answer` asks a coding agent each eval's prompt once with no web and no way to
change anything, and saves the answer to ax/setup/without-docs/<key>.md. An
eval it gets right that way can't show whether the docs work. It uses Claude
Code or Codex, whichever is in brand.json and installed here.

Both save to ax/setup/pretest.json as they go and skip what is already done, so
run them again after changing an eval or after a stop. Never edit that file.

`grade` saves a subagent's grades, {"<key>": {"result", "correct", "why"}}, as
`without_docs` in evals.json (`known_good` with --known-good), and notes the
prompt, criteria and answer they were for. When one of those changes, `check`
asks for a new grade.

`check` reports what is left to do; approving the runs (estimate_runs.py
--approve) makes the same check. Exit 1 on a problem.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_evals  # noqa: E402
import normalize_trace  # noqa: E402
import pick_evals  # noqa: E402
import quick_check  # noqa: E402
import run_agent  # noqa: E402

FILE, ANSWERS, KNOWN_GOOD = "pretest.json", "without-docs", "known-good"
WORKERS = 4  # subscriptions rate-limit above this
SETUP_TIMEOUT, ANSWER_TIMEOUT = 300, 300
MAX_FAILURES = 3  # in a row: the login or the plan ran out, so stop
MAX_CHARS = 40_000  # of the start project, shown to the agent
NOT_CODE = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock", "uv.lock", "poetry.lock"}
INSTALLS_OUTSIDE = re.compile(
    r"\bsudo\b|\bbrew\s+(install|tap)\b|\|\s*(sudo\s+)?(ba|z)?sh\b|"
    r"\b(npm|pnpm|bun)\b[^&;|\n]*\s(-g|--global)\b|\byarn\s+global\b|"
    r"\b(pipx|uv\s+tool|cargo|gem|go)\s+install\b|"
    r"\b(apt|apt-get|apk|dnf|yum)\b[^&;|\n]*\s(install|add)\b|\bpacman\s+-S|"
    r"\bnpm\s+link\b|\bcorepack\s+enable\b|--location[= ]global\b|\b(deno|dotnet\s+tool)\s+install\b[^&;|\n]*\s(-g|--global)\b|"
    r"(>|\b(cp|mv|ln|tee|touch|mkdir|rm)\b[^&;|\n]*\s)\s*[\"']?(~/|\$\{?HOME\b)|"
    r"(?<![/\w])(pip3?|python3?\s+-m\s+pip)\s+install\b(?![^&;|\n]*(\s-t\b|--target))"
)
# Some installers skip their questions when a coding agent runs them. A run's container sets none of these.
AGENT_ENV = re.compile(
    r"AI_AGENT$|CLAUDECODE$|CLAUDE_CODE$|CLAUDE_CODE_IS_COWORK$|CODEX_(CI|SANDBOX|THREAD_ID)$|"
    r"CURSOR_(AGENT|CLI|TRACE_ID|EXTENSION_HOST_ROLE)$|GEMINI_CLI$|OPENCODE(_CLIENT)?$|"
    r"(ANTIGRAVITY|AUGMENT)_AGENT$|COPILOT_|REPL_ID$"
)
VENV = re.compile(r"\bvenv\b|\bvirtualenv\b")
ENDING = (
    "You have no web access and can't run or change anything here, so don't ask to. "
    "Do the task from what you know: give the full answer, with the complete contents "
    "of every file you would write or change and every command you would run."
)


def load(path: str, default: Any) -> Any:
    if not os.path.isfile(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def commands(ev: dict[str, Any]) -> list[str]:
    return [str(c) for c in (ev.get("start") or {}).get("setup_commands") or []]


def fingerprint(*parts: Any) -> str:
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:16]


def setup_id(ev: dict[str, Any]) -> str:
    return fingerprint(commands(ev))


def answer_id(ev: dict[str, Any]) -> str:
    return fingerprint((ev.get("prompts") or [""])[0], commands(ev))


def prompt_id(ev: dict[str, Any]) -> str:
    return fingerprint((ev.get("prompts") or [""])[0])


def grade_id(ax: str, ev: dict[str, Any], field: str) -> str:
    """What a grade was given for: change any of it and the grade no longer counts."""
    folder = ANSWERS if field == "without_docs" else KNOWN_GOOD
    texts = [[c.get("text") for c in ev.get(name) or []] for name in ("criteria", "fail_criteria")]
    return fingerprint(answer_id(ev), texts, load_text(os.path.join(ax, "setup", folder, f"{ev.get('key')}.md")), ev.get(field))


def outside(steps: list[str]) -> bool:
    """Whether the setup installs something outside its own folder."""
    text = "\n".join(steps)
    found = [m.group(0) for m in INSTALLS_OUTSIDE.finditer(text)]
    return any("pip" not in f or "pipx" in f or not VENV.search(text) for f in found)


def project_files(folder: str) -> dict[str, str]:
    files: dict[str, str] = {}
    size = 0
    for root, dirs, names in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d not in run_agent.SKIP_DIRS)
        for name in sorted(names):
            path = os.path.join(root, name)
            if name in NOT_CODE or os.path.getsize(path) > MAX_CHARS:
                continue
            try:
                with open(path, encoding="utf-8") as fh:
                    text = fh.read()
            except (UnicodeDecodeError, OSError):
                continue
            size += len(text)
            if size > MAX_CHARS:
                return files
            files[os.path.relpath(path, folder)] = text
    return files


def try_setup(ev: dict[str, Any], timeout: int = SETUP_TIMEOUT) -> dict[str, Any]:
    """Run one eval's setup as a run would, and say what it left."""
    row: dict[str, Any] = {"id": setup_id(ev), "ok": True, "files": {}}
    if outside(commands(ev)):
        return dict(row, ok=None, error="installs outside its folder, so it wasn't tried here")
    work = tempfile.mkdtemp(prefix="openax-setup-")
    env = {k: v for k, v in os.environ.items() if not AGENT_ENV.match(k)}
    try:
        for command in commands(ev):
            proc = subprocess.run(command, shell=True, cwd=work, env=env, timeout=timeout, text=True,
                                  stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if proc.returncode != 0:
                return dict(row, ok=False, error=f"exited with code {proc.returncode}: {proc.stdout.strip()[-400:]}")
        row["files"] = project_files(work)
        if check_evals.has_project(ev) and not row["files"]:
            return dict(row, ok=False, error="it left no files to work on")
        return row
    except subprocess.TimeoutExpired:
        return dict(row, ok=False, error=f"took over {timeout} seconds")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def question(ev: dict[str, Any], files: dict[str, str]) -> str:
    start = "".join(f"\n--- {name}\n{text}\n" for name, text in files.items())
    folder = f"\n\nThe files in the folder:\n{start}" if start else ""
    return f"{ev['prompts'][0]}{folder}\n\n{ENDING}"


def closed_book(agent: str, model: Optional[str]) -> list[str]:
    """The agent's command with no web and nothing it can change. The prompt goes on stdin."""
    if agent == "claude-code":
        cmd = ["claude", "-p", "--output-format", "stream-json", "--verbose", "--no-session-persistence",
               "--tools", "", *run_agent.ISOLATION, "--mcp-config", run_agent.NO_MCP]
        return cmd + (["--model", model] if model else [])
    spec = {"mode": "answer", "prompt": "", **({"model": model} if model else {})}
    return [c.replace('web_search="live"', 'web_search="disabled"') for c in run_agent.codex_command(spec)["cmd"]]


def answer_env(agent: str) -> dict[str, str]:
    """Claude Code answers on the user's login; on ANTHROPIC_API_KEY only when it says there is no login."""
    if agent != "claude-code" or not os.environ.get("ANTHROPIC_API_KEY"):
        return dict(os.environ)
    env = run_agent.claude_login_env()
    try:
        proc = subprocess.run(["claude", "auth", "status"], env=env, text=True, timeout=30,
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        if json.loads(proc.stdout).get("loggedIn") is not False:
            return env
    except (OSError, ValueError, AttributeError, subprocess.TimeoutExpired):
        return env  # a wrapper or an old version: never bill the key on a guess
    print("Claude Code isn't signed in here, so these answers use ANTHROPIC_API_KEY.", flush=True)
    return dict(os.environ)


def ask(agent: str, model: Optional[str], prompt: str, env: Optional[dict[str, str]] = None) -> tuple[str, Optional[str]]:
    """The answer, and why there is none."""
    with tempfile.TemporaryDirectory(prefix="openax-") as work, tempfile.TemporaryDirectory() as out:
        raw = os.path.join(out, "raw.jsonl")
        try:
            with open(raw, "w", encoding="utf-8") as fh:
                proc = subprocess.run(closed_book(agent, model), cwd=work, input=prompt, text=True, stdout=fh,
                                      stderr=subprocess.STDOUT, timeout=ANSWER_TIMEOUT, env=env)
        except subprocess.TimeoutExpired:
            return "", f"took over {ANSWER_TIMEOUT} seconds"
        summary = normalize_trace.normalize(run_agent.READERS[agent], raw, out)
        text = str(load_text(os.path.join(out, "answer.md"))).strip()
        if summary.get("error") or proc.returncode != 0 or not text:
            return "", f"{summary.get('error') or f'exited with code {proc.returncode}'}: {text[-200:]}"
        return text, None


def save(path: str, data: dict[str, Any]) -> None:
    with open(f"{path}.tmp", "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.replace(f"{path}.tmp", path)


def record(ax: str, section: str, rows: dict[str, Any]) -> None:
    """Add rows to pretest.json now, so a stop loses nothing and `setup` and `answer` can run together."""
    store = os.path.join(ax, "setup", FILE)
    saved = load(store, {})
    saved.setdefault(section, {}).update(rows)
    save(store, saved)


def load_text(path: str) -> str:
    if not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def closed_book_agent(brand: dict[str, Any]) -> Optional[str]:
    wanted = [a for a in brand.get("agents") or [] if a in ("claude-code", "codex")]
    for agent in [*wanted, "claude-code", "codex"]:
        if shutil.which(run_agent.BINARIES[agent]):
            return agent
    return None


def problems(ax: str, data: dict[str, Any]) -> tuple[list[str], list[str]]:
    """What still stops these evals from being run, and what to say in the report."""
    saved = load(os.path.join(ax, "setup", FILE), {})
    errors: list[str] = []
    notes: list[str] = []
    skipped = str(data.get("without_docs_skipped") or "").strip()
    quick = load(os.path.join(ax, "brand.json"), {}).get("check_mode") == "quick"
    if quick and skipped:
        errors.append("Quick checks require the without-docs pretest.")
    if skipped:
        notes.append(f"evals weren't tried without the docs: {skipped}")
    for ev in data.get("evals") or []:
        key = ev.get("key") or "?"
        if commands(ev):
            tried = (saved.get("setup") or {}).get(key) or {}
            if tried.get("id") != setup_id(ev):
                errors.append(f"{key}: its setup hasn't been tried: run pretest.py setup")
            elif tried.get("ok") is False:
                errors.append(f"{key}: its setup fails, {tried.get('error')}")
            elif tried.get("ok") is None:
                notes.append(f"{key}: its setup {tried.get('error')}")
        if not skipped:
            errors += [f"{key}: {why}" for why in closed_book_problems(ax, ev, saved)]
        if ev.get("run") is True:
            good = ev.get("known_good") or {}
            if not load_text(os.path.join(ax, "setup", KNOWN_GOOD, f"{key}.md")).strip():
                errors.append(f"{key}: no known good answer in setup/{KNOWN_GOOD}/{key}.md")
            elif good.get("result") in ("pass", "fail") and stale(ax, ev, "known_good", saved):
                errors.append(f"{key}: {REGRADE.format('known good answer', ' --known-good')}")
            elif good.get("result") != "pass":
                errors.append(f"{key}: its known good answer isn't graded a pass (known_good.result): fix the answer or the criterion it fails")
            if not skipped and pick_evals.known(ev):
                notes.append(f"{key}: picked, though an agent passed it without the docs")
    if not quick and not skipped and not any("without the docs" in e or "without_docs" in e for e in errors):
        for surface, short, tried_again in too_easy(data, saved):
            if tried_again:
                notes.append(f"{surface}: {short}, after replacing the easiest")
            else:
                errors.append(f"{surface}: {short}: replace easy ones with harder tasks and try those (writing-evals.md, \"Without the docs\")")
    return errors, notes


def too_easy(data: dict[str, Any], saved: dict[str, Any]) -> list[tuple[str, str, bool]]:
    """Surfaces with too few evals agents fail without the docs, and whether enough were replaced."""
    by_surface: dict[str, list[dict[str, Any]]] = {}
    for ev in data.get("evals") or []:
        by_surface.setdefault(str(ev.get("surface")), []).append(ev)
    out = []
    for surface, evals in by_surface.items():
        left, want = sum(not pick_evals.known(ev) for ev in evals), min(pick_evals.PER_SURFACE, len(evals))
        if left < want:
            # Each one still short needs a replacement that was tried and turned out easy too.
            still_easy = sum(pick_evals.known(ev) and (saved.get("answers") or {}).get(ev.get("key"), {}).get("replaced") is True
                             for ev in evals)
            out.append((surface, f"agents passed {len(evals) - left} of {len(evals)} evals without the docs, which leaves {left} to run",
                        still_easy >= want - left))
    return out


REGRADE = "its {} was graded before its prompt, criteria or answer changed, or by hand: grade it again and save it with pretest.py grade{}"


def stale(ax: str, ev: dict[str, Any], field: str, saved: dict[str, Any]) -> bool:
    return ((saved.get("grades") or {}).get(ev.get("key")) or {}).get(field) != grade_id(ax, ev, field)


def closed_book_problems(ax: str, ev: dict[str, Any], saved: dict[str, Any]) -> list[str]:
    key = ev.get("key") or "?"
    answered = (saved.get("answers") or {}).get(key) or {}
    if answered.get("id") != answer_id(ev) or not load_text(os.path.join(ax, "setup", ANSWERS, f"{key}.md")).strip():
        return ["not tried without the docs: run pretest.py answer"]
    grade = ev.get("without_docs") or {}
    if grade.get("result") not in ("pass", "fail") or not isinstance(grade.get("correct"), bool):
        return ["its answer without the docs isn't graded: without_docs needs result (pass or fail) and correct (true or false)"]
    if stale(ax, ev, "without_docs", saved):
        return [REGRADE.format("answer without_docs", "")]
    if grade["correct"] and grade["result"] == "fail":
        return [f"a correct answer fails its criteria: change the one it fails ({grade.get('why')})"]
    if not grade["correct"] and grade["result"] == "pass":
        return [f"a wrong answer passes its criteria: add the one that catches it ({grade.get('why')})"]
    return []


def cmd_setup(ax: str, evals: list[dict[str, Any]], saved: dict[str, Any]) -> int:
    done = saved.setdefault("setup", {})
    todo = [ev for ev in evals if commands(ev)
            and not (done.get(ev["key"], {}).get("id") == setup_id(ev) and done[ev["key"]].get("ok"))]
    with cf.ThreadPoolExecutor(WORKERS) as pool:
        for ev, row in zip(todo, pool.map(try_setup, todo)):
            done[ev["key"]] = row
            record(ax, "setup", {ev["key"]: row})
            print(f"{ev['key']}: {'works' if row['ok'] else 'skipped' if row['ok'] is None else 'FAILS'}"
                  + (f", {row['error']}" if row.get("error") else f", {len(row['files'])} files"))
    print(f"{len(todo)} setups tried, {sum(row['ok'] is False for row in done.values())} fail.")
    return 1 if any(row["ok"] is False for row in done.values()) else 0


def replaced(ev: dict[str, Any], done: dict[str, Any], keys: set[str]) -> bool:
    """Whether this prompt takes the place of one agents passed without the docs."""
    old = done.get(ev["key"])
    if old:
        return bool(old.get("replaced") or (old.get("passed") and old.get("prompt") != prompt_id(ev)))
    # A new key can take the place of an easy eval that was removed. Each removed one counts once.
    for key, row in done.items():
        if key not in keys and row.get("passed") and row.get("surface") == ev.get("surface") and not row.get("replaced_by"):
            row["replaced_by"] = ev["key"]
            return True
    return False


def cmd_answer(ax: str, evals: list[dict[str, Any]], keys: set[str], saved: dict[str, Any], agent: Optional[str], model: Optional[str]) -> int:
    brand = load(os.path.join(ax, "brand.json"), {})
    agent = agent or closed_book_agent(brand)
    if not agent or not shutil.which(run_agent.BINARIES[agent]):
        print("Neither Claude Code nor Codex is installed here. Say so in without_docs_skipped in evals.json.", file=sys.stderr)
        return 1
    model = model or (brand.get("models") or {}).get(agent)
    folder = os.path.join(ax, "setup", ANSWERS)
    os.makedirs(folder, exist_ok=True)
    done, setups = saved.setdefault("answers", {}), saved.get("setup") or {}
    path = lambda ev: os.path.join(folder, f"{ev['key']}.md")  # noqa: E731
    todo = [ev for ev in evals if ev.get("prompts")
            and not (done.get(ev["key"], {}).get("id") == answer_id(ev) and os.path.isfile(path(ev)))]
    failed, streak = 0, 0
    env = answer_env(agent) if todo else None
    print(f"Asking {agent}{f' ({model})' if model else ''} {len(todo)} prompts with no web and no tools.", flush=True)
    for at in range(0, len(todo), WORKERS):
        batch = todo[at:at + WORKERS]
        with cf.ThreadPoolExecutor(WORKERS) as pool:
            answers = list(pool.map(
                lambda ev: ask(agent, model, question(ev, (setups.get(ev["key"]) or {}).get("files") or {}), env), batch))
        for ev, (text, error) in zip(batch, answers):
            if error:
                failed, streak = failed + 1, streak + 1
                print(f"{ev['key']}: no answer, {error}", flush=True)
                continue
            streak = 0
            with open(path(ev), "w", encoding="utf-8") as fh:
                fh.write(text + "\n")
            done[ev["key"]] = {"id": answer_id(ev), "prompt": prompt_id(ev), "agent": agent, "surface": ev.get("surface"),
                               "replaced": replaced(ev, done, keys), **({"model": model} if model else {})}
        asked = {ev["key"] for ev in batch}
        record(ax, "answers", {key: row for key, row in done.items() if key in asked or row.get("replaced_by") in asked})
        if streak >= MAX_FAILURES:
            print("Stopped: every answer is failing. Check the agent's login and plan, then run this again.", file=sys.stderr)
            break
    print(f"Answers are in {folder}. Have a subagent grade them (writing-evals.md, \"Without the docs\").")
    return 1 if failed else 0


def cmd_grade(ax: str, path: str, field: str) -> int:
    """Save a subagent's grades with what they were for."""
    store = os.path.join(ax, "setup", "evals.json")
    grades, data = load(path, None), load(store, {})
    if not isinstance(grades, dict) or not grades:
        print(f"{path} needs grades by eval key: {{\"QS-01\": {{\"result\": \"pass\", ...}}}}", file=sys.stderr)
        return 1
    evals = {ev.get("key"): ev for ev in data.get("evals") or []}
    saved = load(os.path.join(ax, "setup", FILE), {})
    answers, ids, bad = saved.get("answers") or {}, saved.get("grades") or {}, []
    for key, grade in grades.items():
        ev = evals.get(key)
        ok = isinstance(grade, dict) and grade.get("result") in ("pass", "fail")
        if ev is None:
            bad.append(f"{key}: no eval has this key")
        elif not ok or (field == "without_docs" and not isinstance(grade.get("correct"), bool)):
            bad.append(f"{key}: needs result (pass or fail)" + (" and correct (true or false)" if field == "without_docs" else ""))
        elif field == "without_docs" and (answers.get(key) or {}).get("id") != answer_id(ev):
            bad.append(f"{key}: its prompt or setup changed since it was answered: run pretest.py answer first")
        elif field == "known_good" and not load_text(os.path.join(ax, "setup", KNOWN_GOOD, f"{key}.md")).strip():
            bad.append(f"{key}: no known good answer in setup/{KNOWN_GOOD}/{key}.md")
        else:
            ev[field] = grade
            ids.setdefault(key, {})[field] = grade_id(ax, ev, field)
            if field == "without_docs":
                answers[key]["passed"] = pick_evals.known(ev)
    if bad:
        print("Nothing saved:\n" + "\n".join(f"  {row}" for row in bad), file=sys.stderr)
        return 1
    save(store, data)
    record(ax, "grades", {key: ids[key] for key in grades})
    if field == "without_docs":
        record(ax, "answers", {key: answers[key] for key in grades})
    print(f"Saved {len(grades)} grades. Run pretest.py check to see what is left.")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("setup", "answer", "grade", "check"):
        p = sub.add_parser(name)
        p.add_argument("ax", help="The ax/ folder")
        if name == "grade":
            p.add_argument("grades", help="JSON file of the subagent's grades, by eval key")
            p.add_argument("--known-good", action="store_true", help="They grade the known good answers")
        if name in ("setup", "answer"):
            p.add_argument("--only", action="append", help="Only this key (repeatable)")
        if name == "answer":
            p.add_argument("--agent", choices=["claude-code", "codex"])
            p.add_argument("--model", help="Default: the agent's model in brand.json")
    args = parser.parse_args(argv)
    data = load(os.path.join(args.ax, "setup", "evals.json"), {})
    # Keys name files in ax/setup/, so one can't be a path.
    paths = [str(ev.get("key")) for ev in data.get("evals") or []
             if ev.get("key") and not check_evals.ID_RE.match(str(ev.get("key")))]
    if paths:
        print("Eval keys must be plain names like QS-01: " + ", ".join(paths), file=sys.stderr)
        return 1
    brand = load(os.path.join(args.ax, "brand.json"), {})
    if brand.get("check_mode") == "quick":
        errors = quick_check.scope_errors(brand, data)
        if errors:
            print("\n".join(errors), file=sys.stderr)
            return 1
    if args.cmd == "grade":
        return cmd_grade(args.ax, args.grades, "known_good" if args.known_good else "without_docs")
    if args.cmd == "check":
        errors, notes = problems(args.ax, data)
        for title, rows in ((f"{len(errors)} problems", errors), ("For the report's Limits", notes)):
            if rows:
                print(f"{title}:\n" + "\n".join(f"  {row}" for row in rows))
        if not errors:
            print("Every eval is ready to run.")
        return 1 if errors else 0
    evals = [ev for ev in data.get("evals") or [] if ev.get("key") and (not args.only or ev["key"] in args.only)]
    saved = load(os.path.join(args.ax, "setup", FILE), {})
    if args.cmd == "setup":
        return cmd_setup(args.ax, evals, saved)
    keys = {ev["key"] for ev in data.get("evals") or [] if ev.get("key")}
    return cmd_answer(args.ax, evals, keys, saved, args.agent, args.model)


if __name__ == "__main__":
    sys.exit(main())
