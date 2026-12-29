#!/usr/bin/env python3
"""Check a run's results.json against its runs, the evals and the files each run wrote.

    python3 check_results.py ax/runs/<date>

Errors (exit 1): a finished run with no grade or answer row, a grade for a
run that isn't in specs.json, a criterion or fail criterion of the eval left
ungraded or one it doesn't have, a verdict with no evidence, evidence naming
a file or line the run didn't write, a `result` that doesn't follow from the
verdicts, no `graded_by`, `graded_by: self` without `why_self`, a failure
with no `recheck`, a run that passed with no `recheck` on its row, a
disagreement with no `settled`, a criterion added after the runs (it belongs
in `noted`, which can't change the result), and a criterion
changed since the user approved the runs that the grade doesn't list in
`criteria_changed`.
Warnings: a run graded by the agent that wrote the evals (`graded_by: self`,
with its reason),
a passing criterion whose evidence names no file, and a run where the
Lightsage CLI's own judge came to the other result. A judge that failed no
criterion but couldn't decide one is a note, not a disagreement.

Ends with what the report lists under Limits: changed criteria, problems no
criterion covers (`noted`), and where the
second check or the CLI's judge disagreed or couldn't decide.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Any, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import approval  # noqa: E402

FILE_REF = re.compile(r"^([\w@][\w@./-]*\.[A-Za-z0-9]+)(?::(\d+)(?:-(\d+))?)?")
RUN_FILES = {"answer.md", "trace.jsonl", "raw.jsonl"}

Finding = tuple[str, str, str]  # level, run, message


def _load(path: str, default: Any) -> Any:
    if not os.path.isfile(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def finished(run_dir: str) -> bool:
    meta = _load(os.path.join(run_dir, "meta.json"), None)
    return meta is not None and not meta.get("error") and not meta.get("skipped")


def evidence_problem(run_dir: str, evidence: str) -> Optional[str]:
    """Why the file or line the evidence names isn't in the run, or None."""
    match = FILE_REF.match(evidence.strip())
    if not match:
        return None
    name, start, end = match.group(1), match.group(2), match.group(3)
    name = name[len("files/"):] if name.startswith("files/") else name
    path = os.path.join(run_dir, name) if name in RUN_FILES else os.path.join(run_dir, "files", name)
    if not os.path.isfile(path):
        return f"evidence names {name}, which the run didn't write"
    if start:
        with open(path, encoding="utf-8", errors="replace") as fh:
            lines = sum(1 for _ in fh)
        last = int(end or start)
        if last > lines:
            return f"evidence names {name}:{last}, but it has {lines} lines"
    return None


def check(runs: str) -> tuple[list[Finding], list[str]]:
    ax = os.path.dirname(os.path.dirname(os.path.abspath(runs)))
    specs = _load(os.path.join(runs, "specs.json"), [])
    evals = {ev.get("key"): ev for ev in _load(os.path.join(ax, "setup", "evals.json"), {}).get("evals") or []}
    results = _load(os.path.join(runs, "results.json"), {})
    approved = _load(approval.path_for(os.path.join(runs, "specs.json")), {})
    found: list[Finding] = []
    notes: list[str] = []

    ids = approval.eval_ids(specs, {"evals": list(evals.values())})
    builds = {(s["id"], s["agent"]) for s in specs if s["id"] in ids}
    answers = {(s["id"], s["agent"]) for s in specs if s["id"] not in ids}
    graded: dict[tuple[str, str], dict[str, Any]] = {}
    for row in results.get("evals") or []:
        run = (row.get("key"), row.get("agent"))
        label = f"{run[1]}/{run[0]}"
        if run in graded:
            found.append(("error", label, "graded twice"))
        graded[run] = row
        if run not in builds:
            found.append(("error", label, "graded, but it isn't an eval spec in specs.json"))
            continue
        run_dir = os.path.join(runs, run[1], run[0])
        ev = evals.get(run[0]) or {}
        if approved.get("check_mode") == "quick" and row.get("graded_by") != "subagent":
            found.append(("error", label, "Quick check results need an independent grader"))
        found += grade_problems(label, row, ev, run_dir)
        found += recheck_problems(label, row, run_dir)
        whole = row.get("recheck")
        if isinstance(whole, dict) and whole.get("agrees") is False:
            notes.append(f"{label}: the second check said a passing run was wrong; "
                         f"settled as {row.get('result')}: {row.get('settled')}")
        for verdict, failed in verdicts_of(row):
            recheck = verdict.get("recheck")
            if isinstance(recheck, dict) and recheck.get("agrees") is False:
                notes.append(f"{label}: the second check disagreed on {verdict.get('text')!r}; "
                             f"settled as {'failed' if failed else 'passed'}: {verdict.get('settled')}")

        changes = row.get("criteria_changed") or []
        for field, name in (("criteria", "criterion"), ("fail_criteria", "fail criterion")):
            before = approved.get(field, {}).get(run[0])
            if before is None:  # Older approvals may only have regular criteria.
                continue
            current = {c["text"] for c in ev.get(field) or []}
            previous = set(before)
            listed = [c for c in changes if c.get("field", "criteria") == field]
            for side, changed in (("before", previous - current), ("after", current - previous)):
                for text in sorted(changed - {c.get(side) for c in listed}):
                    found.append(("error", label, f"{name} changed since the runs were approved, not listed in criteria_changed: {text[:60]}"))
        for change in changes:
            name = "fail criterion" if change.get("field") == "fail_criteria" else "criterion"
            if change.get("before") is None:
                found.append(("error", label, f"{name} added after the runs: take it out of evals.json and the grades, "
                              f"and put the problem in noted: {str(change.get('after'))[:60]}"))
                continue
            if not str(change.get("why") or "").strip():
                found.append(("error", label, f"{name} change needs a reason in why"))
            notes.append(f"{label}: {name} changed from {change.get('before')!r} to {change.get('after')!r}: {change.get('why')}")

        for item in row.get("noted") or []:
            text, evidence = (str(item.get(k) or "").strip() for k in ("text", "evidence"))
            problem = evidence_problem(run_dir, evidence) if evidence else "no evidence"
            if not text or problem:
                found.append(("error", label, f"noted: {problem or 'no text'}: {text[:60]}"))
            notes.append(f"{label}: no criterion covers this, so it doesn't change the result: {text} ({evidence})")

        cli = _load(os.path.join(run_dir, "cli.json"), {})
        verdicts = cli.get("judgeVerdicts") or []
        if verdicts and row.get("result") in ("pass", "fail"):
            undecided = [str(v.get("criterion") or "") for v in verdicts if v.get("pass") is None]
            judge = "fail" if any(v.get("pass") is False for v in verdicts) else "undecided" if undecided else "pass"
            if judge == "undecided":
                notes.append(f"{label}: graded {row['result']}; the Lightsage CLI's judge couldn't decide "
                             + "; ".join(c[:60] for c in undecided))
            elif judge != row["result"]:
                found.append(("warning", label, f"graded {row['result']}, but the Lightsage CLI's judge says {judge}"))
                notes.append(f"{label}: graded {row['result']}; the Lightsage CLI's judge says {judge}")

    for run in sorted(builds - set(graded)):
        if finished(os.path.join(runs, run[1], run[0])):
            found.append(("error", f"{run[1]}/{run[0]}", "finished but not graded"))
    rows = {(a.get("id"), a.get("agent")) for a in results.get("answers") or []}
    for run in sorted(answers - rows):
        if finished(os.path.join(runs, run[1], run[0])):
            found.append(("error", f"{run[1]}/{run[0]}", "finished but has no row under answers"))
    return found, notes


def grade_problems(label: str, row: dict[str, Any], ev: dict[str, Any], run_dir: str) -> list[Finding]:
    found: list[Finding] = []
    if row.get("graded_by") not in ("subagent", "self"):
        found.append(("error", label, "graded_by must be subagent or self"))
    elif row["graded_by"] == "self":
        if not str(row.get("why_self") or "").strip():
            found.append(("error", label, "graded by the agent that wrote the evals: say why in why_self"))
        else:
            found.append(("warning", label, "graded by the agent that wrote the evals"))

    wanted = [c.get("text") for c in ev.get("criteria") or []]
    got = {c.get("text"): c for c in row.get("criteria") or []}
    for text in wanted:
        if text not in got:
            found.append(("error", label, f"criterion not graded: {text[:60]}"))
    for text in got:
        if text not in wanted:
            found.append(("error", label, f"graded a criterion the eval doesn't have: {str(text)[:60]}"))
    wanted_fail = [c.get("text") for c in ev.get("fail_criteria") or []]
    got_fail = {c.get("text"): c for c in row.get("fail_criteria") or []}
    for text in wanted_fail:
        if text not in got_fail:
            found.append(("error", label, f"fail criterion not graded: {text[:60]}"))

    for verdict, key in [(c, "pass") for c in got.values()] + [(c, "met") for c in got_fail.values()]:
        text = str(verdict.get("text"))[:60]
        if not isinstance(verdict.get(key), bool):
            found.append(("error", label, f"{key} must be true or false: {text}"))
            continue
        evidence = (verdict.get("evidence") or "").strip()
        needs_evidence = verdict[key] if key == "met" else True
        if needs_evidence and not evidence:
            found.append(("error", label, f"no evidence: {text}"))
        elif evidence:
            problem = evidence_problem(run_dir, evidence)
            if problem:
                found.append(("error", label, f"{problem}: {text}"))
            elif key == "pass" and verdict[key] and not FILE_REF.match(evidence):
                found.append(("warning", label, f"passes with no file or line as evidence: {text}"))

    passed = all(c.get("pass") is True for c in got.values()) and len(got) >= len(wanted)
    met = any(c.get("met") is True for c in got_fail.values())
    expected = "pass" if passed and not met else "fail"
    if row.get("result") != expected:
        found.append(("error", label, f"result is {row.get('result')!r}, but the verdicts make it {expected}"))
    if ev.get("surface") == "mcp" and row.get("result") == "pass" and not called_mcp(run_dir):
        found.append(("error", label, "passed, but the trace has no MCP tool_call: the run never used the server, "
                      "so it fails (or, with no key, didn't run: surfaces/mcp.md)"))
    return found


def called_mcp(run_dir: str) -> bool:
    path = os.path.join(run_dir, "trace.jsonl")
    if not os.path.isfile(path):
        return False
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict) and event.get("type") == "tool_call" and event.get("server"):
                return True
    return False


def verdicts_of(row: dict[str, Any]) -> list[tuple[dict[str, Any], bool]]:
    """Each verdict in the row, and whether it counts against the run."""
    return ([(c, c.get("pass") is False) for c in row.get("criteria") or []]
            + [(c, c.get("met") is True) for c in row.get("fail_criteria") or []])


def recheck_problems(label: str, row: dict[str, Any], run_dir: str) -> list[Finding]:
    found: list[Finding] = []
    whole = row.get("recheck")
    if whole is None:
        if row.get("result") == "pass" and row.get("graded_by") == "subagent":
            found.append(("error", label, "passed with no second check: add recheck to the row"))
    else:
        found += second_check(label, whole, row.get("settled"), run_dir, "the whole run")
    for verdict, failed in verdicts_of(row):
        text = str(verdict.get("text"))[:60]
        recheck = verdict.get("recheck")
        if recheck is None:
            # A self-grade means nothing here could start a second grader.
            if failed and row.get("graded_by") == "subagent":
                found.append(("error", label, f"failed with no second check (recheck): {text}"))
            continue
        found += second_check(label, recheck, verdict.get("settled"), run_dir, text)
        if isinstance(recheck, dict) and recheck.get("agrees") is True and not failed:
            found.append(("error", label, f"the second check agreed it failed, but it's marked as passing: {text}"))
    return found


def second_check(label: str, recheck: Any, settled: Any, run_dir: str, text: str) -> list[Finding]:
    if not isinstance(recheck, dict) or not isinstance(recheck.get("agrees"), bool):
        return [("error", label, f"recheck needs agrees, true or false: {text}")]
    found: list[Finding] = []
    evidence = str(recheck.get("evidence") or "").strip()
    problem = evidence_problem(run_dir, evidence) if evidence else "no evidence"
    if problem:
        found.append(("error", label, f"second check: {problem}: {text}"))
    if not recheck["agrees"] and not str(settled or "").strip():
        found.append(("error", label, f"the second check disagreed: say how it was settled in settled: {text}"))
    return found


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("run", help="The run folder, ax/runs/<date>")
    args = parser.parse_args(argv)
    if not os.path.isfile(os.path.join(args.run, "specs.json")):
        print(f"No specs.json in {args.run}: give the run folder, ax/runs/<date>.", file=sys.stderr)
        return 1
    found, notes = check(args.run)
    errors = [f for f in found if f[0] == "error"]
    warnings = [f for f in found if f[0] == "warning"]
    print(f"{len(errors)} errors, {len(warnings)} warnings.")
    for title, rows in (("Errors", errors), ("Warnings", warnings)):
        if rows:
            print(f"\n{title}:")
            for _level, run, msg in rows:
                print(f"  {run}: {msg}")
    if notes:
        print("\nFor the report's Limits:")
        for note in notes:
            print(f"  {note}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
