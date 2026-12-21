#!/usr/bin/env python3
"""Pick which evals to run on each surface, and mark them `"run": true` in evals.json.

    python3 pick_evals.py ax/setup/evals.json [--per-surface 5] [--count cli=3]
                          [--add QS-04] [--drop WF-02]

Ranks a surface's evals by reach times risk (then reach, then key) and takes
the top ones under these rules: never an eval an agent passed without the docs
(`without_docs.result`, from pretest.py), the best drift eval first, then at least 1
quickstart and 2 workflows, and never two evals that test the same
operations the same way (same covers and, for workflows, the same angle). A
surface with fewer evals left gets fewer picks. The same evals.json and
options always give the same picks.
--count sets one surface's number, and --add and --drop apply the user's own
changes after the rules, so they may break them.

Also gives each eval without one an `id` (`ev_` and 12 hex digits). It never
changes: Lightsage matches a rerun's evals to the saved ones by it, so a
reworded eval keeps its history.

Prints one JSON object: each surface's evals with their score and whether
they were picked, and the number picked. Exit 1 if a key in --add or --drop
doesn't exist.
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from typing import Any, Callable, Optional

PER_SURFACE = 5


def score(ev: dict[str, Any]) -> int:
    reach, risk = ev.get("reach"), ev.get("risk")
    return reach * risk if isinstance(reach, int) and isinstance(risk, int) else 0


def known(ev: dict[str, Any]) -> bool:
    """Whether an agent passed it without the docs, so running it says nothing about them."""
    return (ev.get("without_docs") or {}).get("result") == "pass"


def is_workflow(ev: dict[str, Any]) -> bool:
    return (ev.get("key") or "").startswith("WF")


def job(ev: dict[str, Any]) -> Optional[tuple]:
    """What an eval tests: its operations and, for a workflow, its angle."""
    covers = frozenset(str(c).strip() for c in ev.get("covers") or [] if str(c).strip())
    return (covers, ev.get("angle") if is_workflow(ev) else None) if covers else None


def pick(evals: list[dict[str, Any]], count: int) -> list[str]:
    """The keys to run from one surface's evals."""
    ranked = sorted((ev for ev in evals if not known(ev)), key=lambda ev: (-score(ev), -(ev.get("reach") or 0), ev.get("key") or ""))
    picked: list[dict[str, Any]] = []
    seen: set[tuple] = set()

    def take(wanted: Callable[[dict[str, Any]], bool]) -> bool:
        for ev in ranked:
            same = job(ev)
            if len(picked) < count and ev not in picked and wanted(ev) and (same is None or same not in seen):
                picked.append(ev)
                seen.add(same)
                return True
        return False

    take(lambda ev: ev.get("drift") is True)
    while sum(not is_workflow(ev) for ev in picked) < 1 and take(lambda ev: not is_workflow(ev)):
        pass
    while sum(is_workflow(ev) for ev in picked) < 2 and take(is_workflow):
        pass
    while take(lambda ev: True):
        pass
    return [ev["key"] for ev in picked]


def counts(values: list[str]) -> dict[str, int]:
    out = {}
    for value in values:
        surface, _, n = value.partition("=")
        out[surface.strip()] = int(n)
    return out


def new_id() -> str:
    return "ev_" + uuid.uuid4().hex[:12]


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("evals", help="Path to evals.json")
    parser.add_argument("--per-surface", type=int, default=PER_SURFACE)
    parser.add_argument("--count", action="append", default=[], help="surface=N for one surface (repeatable)")
    parser.add_argument("--add", action="append", default=[], help="Run this key too (repeatable)")
    parser.add_argument("--drop", action="append", default=[], help="Don't run this key (repeatable)")
    args = parser.parse_args(argv)
    with open(args.evals, encoding="utf-8") as fh:
        data = json.load(fh)

    evals = data.get("evals") or []
    keys = {ev.get("key") for ev in evals}
    unknown = [k for k in args.add + args.drop if k not in keys]
    if unknown:
        print(f"No eval with key {', '.join(unknown)}.", file=sys.stderr)
        return 1

    per = counts(args.count)
    by_surface: dict[str, list[dict[str, Any]]] = {}
    for ev in evals:
        by_surface.setdefault(ev.get("surface") or "?", []).append(ev)
    run = set()
    for surface, items in by_surface.items():
        run.update(pick(items, per.get(surface, args.per_surface)))
    run = (run | set(args.add)) - set(args.drop)

    for ev in evals:
        ev["run"] = ev.get("key") in run
        ev.setdefault("id", new_id())
    with open(args.evals, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    out = {
        surface: [
            {"key": ev.get("key"), "name": ev.get("name"), "score": score(ev), "drift": ev.get("drift") is True,
             "picked": ev["run"], "passes_without_docs": known(ev), "why": ev.get("why")}
            for ev in sorted(items, key=lambda ev: (not ev["run"], -score(ev), ev.get("key") or ""))
        ]
        for surface, items in by_surface.items()
    }
    print(json.dumps({"surfaces": out, "picked": len([ev for ev in evals if ev["run"]])}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
