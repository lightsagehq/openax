"""The user's approval of a specs.json, so no run starts on specs they didn't agree to.

estimate_runs.py --approve (or --approve-auto, in auto mode) writes
approved.json next to specs.json, with a fingerprint of the specs, the user's
reply, whether auto mode approved it, and each picked eval's criteria.
run_agent.py and `cli_runs.py config` refuse specs whose fingerprint doesn't
match, so any change after the user agreed needs a new yes, and
check_results.py flags criteria changed since then.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from typing import Any, Optional

FILE = "approved.json"
ONLY = "only.json"


def fingerprint(specs: list[dict[str, Any]]) -> str:
    return hashlib.sha256(json.dumps(specs, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def path_for(specs_path: str) -> str:
    return os.path.join(os.path.dirname(os.path.abspath(specs_path)), FILE)


def eval_ids(specs: list[dict[str, Any]], evals: dict[str, Any]) -> set[str]:
    """The ids of the eval runs: every build spec, and an answer spec named after an eval (a docs eval)."""
    keys = {ev.get("key") for ev in evals.get("evals") or []}
    return {s.get("id") for s in specs if s.get("mode") == "build" or s.get("id") in keys}


def only(specs_path: str) -> Optional[list[str]]:
    """The ids a rerun was limited to, or None for a whole run."""
    path = os.path.join(os.path.dirname(os.path.abspath(specs_path)), ONLY)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return list(json.load(fh))


def unpicked(specs: list[dict[str, Any]], evals: dict[str, Any], only: Optional[list[str]] = None,
             *, rerun: bool = False) -> list[str]:
    """Eval specs for evals not marked `"run": true`, and picked evals with no spec (of `only`, on a rerun)."""
    picked = {ev.get("key") for ev in evals.get("evals") or [] if ev.get("run") is True}
    if only is not None:
        picked &= set(only)
    built = eval_ids(specs, evals)
    missing = set() if rerun and only is None else picked - built
    return [f"{key} has a spec but isn't marked run: true" for key in sorted(built - picked)] + [
        f"{key} is marked run: true but has no spec" for key in sorted(missing)
    ]


def save(specs_path: str, specs: list[dict[str, Any]], reply: str, summary: str,
         evals: Optional[dict[str, Any]] = None, auto: bool = False,
         check_mode: str = "full") -> str:
    path = path_for(specs_path)
    picked = [ev for ev in (evals or {}).get("evals") or [] if ev.get("run") is True]
    snapshot = {
        field: {ev["key"]: [c["text"] for c in ev.get(field) or []] for ev in picked}
        for field in ("criteria", "fail_criteria")
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"specs": fingerprint(specs), "runs": summary, "reply": reply, "auto": auto,
                   "check_mode": check_mode, **snapshot,
                   "approved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, fh, indent=2)
    return path


def problem(specs_path: str, specs: list[dict[str, Any]]) -> Optional[str]:
    """Why these specs can't run yet, or None once the user has agreed to exactly them."""
    path = path_for(specs_path)
    if not os.path.exists(path):
        return (f"No approval for {specs_path}. Ask the user as step 3 says, then run "
                "estimate_runs.py with --approve and their reply.")
    with open(path, encoding="utf-8") as fh:
        saved = json.load(fh)
    if saved.get("specs") != fingerprint(specs):
        return (f"{specs_path} changed after the user agreed to it. Show them the new estimate, "
                "then run estimate_runs.py with --approve and their reply.")
    return None
