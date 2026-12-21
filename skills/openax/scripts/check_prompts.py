#!/usr/bin/env python3
"""Check a prompts.json before anyone runs it.

    python3 check_prompts.py ax/setup/prompts.json --brand ax/brand.json

Errors (exit 1): an Agent Preference prompt that names the product or its
competitor, a problem prompt that uses a category term or any product name,
and a `style` that is neither category nor problem.
Warnings: prompts that point at a local project, problem evals with no
`category_terms`, and no problem eval at all.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from typing import Any, Optional

STYLES = {"category", "problem"}
ON_DISK = re.compile(r"\b(this|my|our) (app|project|repo|codebase)\b", re.I)

Finding = tuple[str, str, str]  # level, key, message


def has_term(text: str, term: str) -> bool:
    return bool(re.search(r"(?<!\w)" + re.escape(term.strip()) + r"(?!\w)", text, re.I))


def domain_name(domain: str) -> str:
    host = re.sub(r"^https?://", "", domain).split("/")[0]
    return host.removeprefix("www.").split(".")[0]


def check(data: dict[str, Any], brand: dict[str, Any]) -> list[Finding]:
    found: list[Finding] = []
    product = [brand.get("name") or "", *(brand.get("aliases") or [])]
    competitors = {
        (c.get("domain") or "").lower(): [c.get("name") or "", domain_name(c.get("domain") or "")]
        for c in brand.get("competitors") or []
    }
    every_name = [n for n in product + [n for names in competitors.values() for n in names] if n]
    terms = [w for w in data.get("category_terms") or [] if str(w).strip()]

    for p in data.get("prompts") or []:
        if ON_DISK.search(p.get("text") or ""):
            found.append(("warning", "prompts", f"points at a local project, so agents search the disk: {p.get('text')[:60]}"))

    evals = data.get("agent_preference_evals") or []
    for ev in evals:
        key = ev.get("key") or "?"
        style = ev.get("style", "category")
        if style not in STYLES:
            found.append(("error", key, "style must be category or problem"))
        if style == "problem" and not terms:
            found.append(("warning", key, "problem eval but no category_terms to check against"))
        names = [n for n in product + competitors.get((ev.get("competitor") or "").lower(), []) if n]
        for prompt in ev.get("prompts") or []:
            short = prompt[:60]
            for name in names:
                if has_term(prompt, name):
                    found.append(("error", key, f"names {name}: {short}"))
            if style == "problem":
                for term in terms + [n for n in every_name if n not in names]:
                    if has_term(prompt, term):
                        found.append(("error", key, f"problem prompt uses {term!r}: {short}"))
            if ON_DISK.search(prompt):
                found.append(("warning", key, f"points at a local project, so agents search the disk: {short}"))
    if evals and not any(ev.get("style") == "problem" for ev in evals):
        found.append(("warning", "-", "no problem Agent Preference eval"))
    return found


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("prompts", help="Path to prompts.json")
    parser.add_argument("--brand", required=True, help="Path to brand.json")
    args = parser.parse_args(argv)
    with open(args.prompts, encoding="utf-8") as fh:
        data = json.load(fh)
    with open(args.brand, encoding="utf-8") as fh:
        brand = json.load(fh)

    found = check(data, brand)
    errors = [f for f in found if f[0] == "error"]
    warnings = [f for f in found if f[0] == "warning"]
    print(f"{len(data.get('agent_preference_evals') or [])} Agent Preference evals: {len(errors)} errors, {len(warnings)} warnings.")
    for title, rows in (("Errors", errors), ("Warnings", warnings)):
        if rows:
            print(f"\n{title}:")
            for _level, key, msg in rows:
                print(f"  {key}: {msg}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
