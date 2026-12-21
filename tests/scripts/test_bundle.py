from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "skills", "openax", "scripts")
sys.path.insert(0, SCRIPTS)

import bundle  # noqa: E402

EXAMPLE = os.path.join(SCRIPTS, "..", "schema", "example.bundle.json")


def example() -> dict:
    with open(EXAMPLE, encoding="utf-8") as fh:
        return json.load(fh)


class BundleTest(unittest.TestCase):
    def test_example_passes_and_build_round_trips(self):
        self.assertEqual(bundle.check(example()), [])
        ex = example()
        with tempfile.TemporaryDirectory() as ax:
            os.makedirs(os.path.join(ax, "setup"))
            files = {
                "brand.json": {**ex["brand"], "competitors": ex["competitors"], "notes": "stays local"},
                "setup/prompts.json": {k: ex[k] for k in ("topics", "prompts", "agent_preference_evals")},
                "setup/evals.json": {"product": "Lumen Mail", "evals": ex["evals"]},
                "tasks.json": {"tasks": ex["tasks"]},
            }
            for name, data in files.items():
                with open(os.path.join(ax, name), "w", encoding="utf-8") as fh:
                    json.dump(data, fh)
            first, second = bundle.build(ax), bundle.build(ax)
            self.assertFalse(os.path.exists(os.path.join(ax, ".bundle-id")))
        self.assertEqual(bundle.check(first), [])
        self.assertNotEqual(first["bundle_id"], second["bundle_id"])
        self.assertNotIn("notes", first["brand"])
        self.assertEqual(first["evals"], ex["evals"])

    def test_docs_covers_become_page_paths_and_skills_covers_go(self):
        ev = {"key": "QS-01", "name": "x", "prompts": ["Lumen?"], "criteria": [{"text": "x", "source": "https://docs.lumen.dev/a"}]}
        evals = {
            "operations": {"docs": [
                {"name": "install", "source": "https://docs.lumen.dev/start/install/?v=2#npm"},
                {"name": "setup", "source": "https://docs.lumen.dev/start/install"},
                {"name": "home", "source": "https://docs.lumen.dev"},
                {"name": "no page"},
            ]},
            "evals": [
                {**ev, "surface": "docs", "covers": ["install", "setup", "home", "/limits"]},
                {**ev, "key": "QS-02", "surface": "docs", "covers": ["no page"]},
                {**ev, "key": "QS-03", "surface": "skills", "covers": ["install"]},
                {**ev, "key": "QS-04", "surface": "sdk", "covers": ["install"]},
            ],
        }
        with tempfile.TemporaryDirectory() as ax:
            os.makedirs(os.path.join(ax, "setup"))
            with open(os.path.join(ax, "setup", "evals.json"), "w", encoding="utf-8") as fh:
                json.dump(evals, fh)
            built = bundle.build(ax)
        self.assertEqual([e.get("covers") for e in built["evals"]],
                         [["/start/install", "/", "/limits"], ["no page"], None, ["install"]])
        built["evals"][2]["covers"] = ["install"]
        found = [p for p in bundle.check(built) if ".covers" in p]
        self.assertEqual(found, [
            "evals[QS-02].covers: 'no page' is not a docs page path starting with /; give that operation its docs page in operations.docs",
            "evals[QS-03].covers: Lightsage takes none on a skills eval"])

    def test_a_preference_task_is_accepted(self):
        data = copy.deepcopy(example())
        data["tasks"][0]["action_type"] = "agent_preference"
        self.assertEqual(bundle.check(data), [])

    def test_every_agent_the_picker_offers_is_allowed(self):
        ex = example()
        ex["evals"][0]["agents"] = ["claude-code", "codex", "opencode", "pi"]
        self.assertEqual(bundle.check(ex), [])
        with open(os.path.join(os.path.dirname(EXAMPLE), "bundle.v1.json"), encoding="utf-8") as fh:
            schema = json.load(fh)
        self.assertEqual(set(schema["$defs"]["agents"]["items"]["enum"]), bundle.AGENTS)

    def test_covers_must_fit_the_surface(self):
        def problems(surface, covers):
            data = copy.deepcopy(example())
            data["evals"][0].update(surface=surface, covers=covers)
            return bundle.check(data)

        [docs] = problems("docs", ["idempotent requests"])
        self.assertIn(".covers: 'idempotent requests' is not a docs page path", docs)
        self.assertEqual(problems("docs", ["/api/idempotent_requests"]), [])
        [skills] = problems("skills", ["lumen-setup"])
        self.assertIn(".covers: Lightsage takes none on a skills eval", skills)
        self.assertEqual(problems("skills", []), [])

    def test_a_bundle_with_problems_is_not_written(self):
        ex = example()
        ex["evals"][0].update(surface="docs", covers=["idempotent requests"])
        with tempfile.TemporaryDirectory() as ax:
            os.makedirs(os.path.join(ax, "setup"))
            for name, data in {
                "brand.json": {**ex["brand"], "competitors": ex["competitors"]},
                "setup/prompts.json": {k: ex[k] for k in ("topics", "prompts", "agent_preference_evals")},
                "setup/evals.json": {"evals": ex["evals"]},
                "tasks.json": {"tasks": ex["tasks"]},
            }.items():
                with open(os.path.join(ax, name), "w", encoding="utf-8") as fh:
                    json.dump(data, fh)
            out = os.path.join(ax, "out.json")
            self.assertEqual(bundle.main(["build", ax, "--out", out]), 1)
            self.assertFalse(os.path.exists(out))

    def test_problems_name_their_path(self):
        bad = copy.deepcopy(example())
        bad["brand"]["domain"] = "https://lumen.dev"
        bad["agent_preference_evals"][0]["competitor"] = "sendgrid.com"
        bad["competitors"].append({"name": "RDS", "domain": "aws.amazon.com/rds"})
        bad["evals"][0]["surface"] = "website"
        bad["evals"][0]["agents"] = ["gemini"]
        bad["evals"][0]["mcps"][0]["headers"] = {"Authorization": "Bearer abc"}
        bad["tasks"][0]["why"] = "Our key sk-live-0123456789abcdefXYZ leaked"
        bad["evals"].append({**copy.deepcopy(bad["evals"][0]), "key": "QS-03"})
        found = "\n".join(bundle.check(bad))
        for expected in [
            "brand.domain: must be a bare domain",
            "competitors[aws.amazon.com/rds].domain: must be a bare domain",
            "agent_preference_evals[AP-01].competitor",
            "evals[QS-02].surface",
            "evals[QS-02].agents: unknown agent 'gemini'",
            "evals[QS-02].mcps[lumen]: header and env values must reference a secret",
            "tasks[0].why: looks like a secret",
            "evals[ev_3f9a1c27b604]: an id must be unique",
        ]:
            self.assertIn(expected, found)


if __name__ == "__main__":
    unittest.main()
