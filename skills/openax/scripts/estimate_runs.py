#!/usr/bin/env python3
"""Count the runs in specs.json for each agent, and roughly how many tokens they use.

    python3 estimate_runs.py ax/runs/<date>/specs.json --brand ax/brand.json
    python3 estimate_runs.py ax/runs/<date>/specs.json --brand ax/brand.json --approve "<the user's reply>"
    python3 estimate_runs.py ax/runs/<date>/specs.json --brand ax/brand.json --approve-auto

Prints one JSON object with the runs per agent, which runner runs them, and a
token range. Exit 1 if the eval specs aren't exactly the evals marked
`"run": true` in --evals. Use --rerun to allow a subset of the picks after a fix.

--approve, once the user has agreed, checks evals.json and prompts.json again
(check_evals.py offline, check_prompts.py, and on a first run pretest.py) and, if nothing fails, writes
approved.json next to the specs with their fingerprint and the reply.
run_agent.py and `cli_runs.py config` run only approved specs.

--approve-auto approves without asking, when the user chose auto mode in
step 1: brand.json has `auto` with their reply and `max_runs`. It fails when
the runs are more than `max_runs` (ask the user then), and on a rerun (another
run folder in ax/runs was approved), since auto mode covers the first run only.

The per-run numbers are medians from OpenAX's own test runs
on Claude Code (cache reads included), rounded; a run can use half or twice as
much. They are an estimate to show the user before asking, not a quote.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import approval  # noqa: E402
import check_evals  # noqa: E402
import check_prompts  # noqa: E402
import pretest  # noqa: E402
import quick_check  # noqa: E402

TOKENS_PER_RUN = {"answer": 150_000, "build": 250_000}


def estimate(specs: List[Dict[str, Any]], brand: Dict[str, Any]) -> Dict[str, Any]:
    runners = brand.get("runners") or {}
    agents = brand.get("agents") or sorted({s["agent"] for s in specs})
    per_agent = {}
    for agent in agents:
        counts = {"answer": 0, "build": 0}
        for s in specs:
            if s["agent"] == agent:
                counts[s["mode"]] += 1
        if not any(counts.values()):
            continue
        tokens = sum(TOKENS_PER_RUN[m] * n for m, n in counts.items())
        per_agent[agent] = {"runner": runners.get(agent, "cli"), "runs": sum(counts.values()), **counts,
                            "tokens_low": tokens // 2, "tokens_high": tokens * 2}
    total = sum(a["runs"] for a in per_agent.values())
    low = sum(a["tokens_low"] for a in per_agent.values())
    high = sum(a["tokens_high"] for a in per_agent.values())
    return {"runs": total, "agents": per_agent, "tokens_low": low, "tokens_high": high,
            "summary": f"{total} runs on {len(per_agent)} agent{'s' if len(per_agent) != 1 else ''}, "
                       f"roughly {millions(low)} to {millions(high)} million tokens in all"}


def millions(n: int) -> str:
    return f"{n / 1_000_000:.1f}".rstrip("0").rstrip(".")


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("specs")
    p.add_argument("--brand", default="ax/brand.json")
    p.add_argument("--evals", default="ax/setup/evals.json")
    p.add_argument("--prompts", default="ax/setup/prompts.json")
    p.add_argument("--rerun", action="store_true", help="Allow specs for a subset of the picked evals")
    approve = p.add_mutually_exclusive_group()
    approve.add_argument("--approve", metavar="REPLY", help="The user's reply agreeing to these runs")
    approve.add_argument("--approve-auto", action="store_true", help="Approve under the auto mode the user chose in step 1")
    a = p.parse_args(argv)
    with open(a.specs) as f:
        specs = json.load(f)
    with open(a.brand) as f:
        brand = json.load(f)
    result = estimate(specs, brand)
    print(json.dumps(result, indent=2))

    evals = None
    if os.path.exists(a.evals):
        with open(a.evals) as f:
            evals = json.load(f)
    only = approval.only(a.specs)
    problems = approval.unpicked(specs, evals, only, rerun=a.rerun) if evals is not None else []
    quick = brand.get("check_mode") == "quick"
    if quick:
        problems += quick_check.spec_errors(brand, evals or {}, specs)
    approving = a.approve is not None or a.approve_auto
    reply = (a.approve or "").strip()
    if a.approve is not None and not reply:
        problems.append("--approve needs the user's reply")
    if quick and a.approve_auto:
        problems.append("Quick checks need the user's reply with --approve.")
    elif a.approve_auto and (a.rerun or only is not None):
        problems.append("A rerun needs the user's reply with --approve")
    elif a.approve_auto:
        auto_problems, reply = auto_reply(brand, result["runs"], a.specs)
        problems += auto_problems
    if approving:
        problems += setup_errors(evals, a.prompts, brand, check_evals.load_questions(a.evals))
        # A rerun keeps the first run's evals, so there is nothing new to try.
        rerun = (a.rerun or only is not None) and (bool(earlier_runs(a.specs)) or os.path.exists(approval.path_for(a.specs)))
        if evals is not None and (quick or not rerun):
            problems += pretest.problems(os.path.dirname(os.path.dirname(os.path.abspath(a.evals))), evals)[0]
    if problems:
        print("\nNot approved:" if approving else "\nProblems:", file=sys.stderr)
        for problem in problems:
            print(f"  {problem}", file=sys.stderr)
        return 1
    if approving:
        saved = approval.save(a.specs, specs, reply, result["summary"], evals,
                              auto=a.approve_auto, check_mode=brand.get("check_mode", "full"))
        print(f"Approved: wrote {saved}")
    return 0


def earlier_runs(specs_path: str) -> List[str]:
    """The other run folders the user approved."""
    this = os.path.dirname(os.path.abspath(specs_path))
    runs_dir = os.path.dirname(this)
    return sorted(name for name in os.listdir(runs_dir)
                  if os.path.join(runs_dir, name) != this and os.path.exists(os.path.join(runs_dir, name, approval.FILE)))


def auto_reply(brand: Dict[str, Any], runs: int, specs_path: str) -> Tuple[List[str], str]:
    """Why auto mode can't approve these runs, and the reply to record when it can."""
    auto = brand.get("auto")
    ask = "ask the user as step 3 says, then run with --approve and their reply"
    if not isinstance(auto, dict) or not str(auto.get("reply") or "").strip():
        return [f"auto mode is off: brand.json has no auto.reply; {ask}"], ""
    limit = auto.get("max_runs")
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        return [f"auto.max_runs must be a whole number of runs; {ask}"], ""
    problems = []
    if runs > limit:
        problems.append(f"{runs} runs is over the limit of {limit} the user set for auto mode; {ask}")
    earlier = earlier_runs(specs_path)
    if earlier:
        problems.append(f"auto mode covers the first run only, and ax/runs/{earlier[-1]} ran before; {ask}")
    return problems, f"auto: {str(auto['reply']).strip()}"


def setup_errors(evals: Optional[Dict[str, Any]], prompts_path: str, brand: Dict[str, Any],
                 questions: Dict[str, Any]) -> List[str]:
    """The errors check_evals.py (offline) and check_prompts.py would report."""
    found = []
    if evals is not None:
        found += check_evals.check(evals, offline=True) + check_evals.plan(evals, questions)
    if brand.get("check_mode") != "quick" and os.path.exists(prompts_path):
        with open(prompts_path) as f:
            found += check_prompts.check(json.load(f), brand)
    return [f"{key}: {msg}" for level, key, msg in found if level == "error"]


if __name__ == "__main__":
    sys.exit(main())
