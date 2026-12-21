"""Scope of a Quick check, shared by spec generation and approval."""
from __future__ import annotations

from typing import Any


def scope_errors(brand: dict[str, Any], data: dict[str, Any]) -> list[str]:
    errors = []
    agents = brand.get("agents") or []
    if len(agents) != 1:
        errors.append("Choose one agent for a Quick check.")
    surface = brand.get("quick_surface")
    if not surface or surface not in (brand.get("surfaces") or []):
        errors.append("Choose a quick_surface from the product's surfaces.")
    evals = data.get("evals") or []
    if len(evals) != 3 or any(ev.get("surface") != surface for ev in evals):
        errors.append("Write three Quick check evals, all on the chosen surface.")
    return errors


def spec_errors(brand: dict[str, Any], data: dict[str, Any], specs: list[dict[str, Any]]) -> list[str]:
    errors = scope_errors(brand, data)
    eligible = {ev.get("key") for ev in data.get("evals") or []
                if ev.get("run") is True and (ev.get("without_docs") or {}).get("result") == "fail"}
    keys = [s.get("id") for s in specs]
    if len(keys) != len(set(keys)) or any(key not in eligible for key in keys):
        errors.append("Quick checks run each picked eval once, only after it failed without the docs.")
    if any(s.get("agent") not in (brand.get("agents") or []) for s in specs):
        errors.append("Quick check specs must use the chosen agent.")
    return errors
