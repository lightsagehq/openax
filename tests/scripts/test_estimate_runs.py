"""Run from the repo root: python3 -I -m unittest discover -s tests/scripts"""

from __future__ import annotations

import importlib.util
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location("estimate_runs", os.path.join(ROOT, "skills", "openax", "scripts", "estimate_runs.py"))
estimate_runs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(estimate_runs)

SPECS = [{"id": "AP-01-1", "agent": "claude-code", "mode": "answer"},
         {"id": "AP-01-1", "agent": "codex", "mode": "answer"},
         {"id": "QS-01", "agent": "claude-code", "mode": "build"}]


class Estimate(unittest.TestCase):
    def test_counts_the_specs_each_agent_has(self):
        r = estimate_runs.estimate(SPECS, {"agents": ["claude-code", "codex"], "runners": {"claude-code": "local"}})
        self.assertEqual(r["runs"], 3)
        self.assertEqual(r["agents"]["claude-code"]["runner"], "local")
        self.assertEqual(r["agents"]["codex"]["runner"], "cli")
        self.assertEqual(r["agents"]["codex"]["build"], 0)
        self.assertEqual(r["tokens_low"], 275_000)
        self.assertEqual(r["summary"], "3 runs on 2 agents, roughly 0.3 to 1.1 million tokens in all")


if __name__ == "__main__":
    unittest.main()
