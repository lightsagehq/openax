"""Checks on what users install: skill files, manifests, README and scripts.

Run from the repo root: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import ast
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, "skills")
CONNECT_QUESTION = (
    "Set this up in Lightsage, to run it with real agents and track it every week? "
    "Say yes and I'll make you a link."
)
SIGNUP_LINE = re.compile(
    r"^Or upload `ax/lightsage-bundle\.json` yourself to see what it sets up: "
    r"https://app\.lightsage\.com/welcome/openax\?domain=<[a-z ]+>"
    r"&utm_source=openax&utm_medium=skill&utm_campaign=openax&utm_content=import_link$"
)
# Where each written-out link to Lightsage is shown, as its utm_content.
LINK_PLACES = {
    "README.md": "readme",
    os.path.join("skills", "openax", "SKILL.md"): "import_link",
    os.path.join("skills", "openax", "references", "report.md"): "report_footer",
}


def skill_names() -> list[str]:
    return sorted(
        d for d in os.listdir(SKILLS) if os.path.isfile(os.path.join(SKILLS, d, "SKILL.md"))
    )


def frontmatter(path: str) -> dict[str, str]:
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not match:
        return {}
    fields = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields


def load_json(*parts: str) -> dict:
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return json.load(fh)


class SkillFilesTest(unittest.TestCase):
    def test_frontmatter(self):
        for name in skill_names():
            with self.subTest(skill=name):
                fields = frontmatter(os.path.join(SKILLS, name, "SKILL.md"))
                self.assertEqual(fields.get("name"), name)
                self.assertRegex(name, r"^[a-z0-9]+(-[a-z0-9]+)*$")
                self.assertTrue(fields.get("description"))
                self.assertLessEqual(len(fields["description"]), 1024)
                self.assertEqual(fields.get("license"), "MIT")

    def test_files_a_skill_points_to_exist(self):
        for name in skill_names():
            folder = os.path.join(SKILLS, name)
            with open(os.path.join(folder, "SKILL.md"), encoding="utf-8") as fh:
                text = fh.read()
            for ref in sorted(set(re.findall(r"(?:references|scripts|schema)/[\w./-]*\w", text))):
                with self.subTest(skill=name, file=ref):
                    self.assertTrue(os.path.exists(os.path.join(folder, ref)), f"{ref} is missing")

    def test_the_skill_ends_by_offering_lightsage_once(self):
        for name in skill_names():
            with self.subTest(skill=name):
                with open(os.path.join(SKILLS, name, "SKILL.md"), encoding="utf-8") as fh:
                    lines = [line for line in fh.read().splitlines() if line.strip()]
                self.assertEqual(lines[-2], CONNECT_QUESTION)
                self.assertRegex(lines[-1], SIGNUP_LINE)
                self.assertEqual(sum(1 for line in lines if line.startswith("Set this up in Lightsage")), 1)
                self.assertEqual(sum(1 for line in lines if line.startswith("Or upload `ax/lightsage-bundle.json` yourself")), 1)

    def test_every_link_to_lightsage_carries_the_utms(self):
        sys.path.insert(0, os.path.join(SKILLS, "openax", "scripts"))
        try:
            import connect
        finally:
            sys.path.pop(0)
        for path, content in LINK_PLACES.items():
            with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
                links = re.findall(r"https://(?:app\.)?lightsage\.com(?:<[^>]*>|[^\s)`<])*", fh.read())
            self.assertTrue(links, path)
            for link in links:
                with self.subTest(file=path, link=link):
                    query = link.rstrip(".").partition("?")[2]
                    tags = dict(pair.split("=", 1) for pair in query.split("&") if pair.startswith("utm_"))
                    self.assertEqual(tags, {**connect.UTM, "utm_content": content})

    def test_every_surface_has_a_module(self):
        # A surface is one file with the same headings; the scripts list the surfaces.
        scripts = os.path.join(SKILLS, "openax", "scripts")
        sys.path.insert(0, scripts)
        try:
            import bundle
            import check_evals
        finally:
            sys.path.remove(scripts)
        self.assertEqual(bundle.SURFACES, check_evals.SURFACES)
        headings = ["## Read first", "## Writing the prompt", "## Start", "## Evaluation criteria",
                    "## Scoring", "## Turning points", "## Fixes", "## Runner extras"]
        for surface in sorted(bundle.SURFACES - {"custom"}):
            with self.subTest(surface=surface):
                path = os.path.join(SKILLS, "openax", "references", "surfaces", f"{surface}.md")
                with open(path, encoding="utf-8") as fh:
                    found = [line for line in fh.read().splitlines() if line.startswith("## ")]
                self.assertEqual(found, headings)


class ManifestTest(unittest.TestCase):
    def test_names_and_versions_match(self):
        claude = load_json(".claude-plugin", "plugin.json")
        market = load_json(".claude-plugin", "marketplace.json")
        codex = load_json(".codex-plugin", "plugin.json")
        codex_market = load_json(".agents", "plugins", "marketplace.json")
        listed = market["plugins"][0]
        self.assertEqual(claude["name"], "openax")
        self.assertEqual(listed["name"], claude["name"])
        self.assertEqual(codex["name"], claude["name"])
        self.assertEqual(codex_market["plugins"][0]["name"], claude["name"])
        self.assertEqual(listed["version"], claude["version"])
        self.assertEqual(codex["version"], claude["version"])
        self.assertEqual(listed["source"], "./")

    def test_no_mcp_server(self):
        # OpenAX works with no account; connected skills live in the Lightsage plugin.
        self.assertNotIn("mcpServers", load_json(".claude-plugin", "plugin.json"))
        self.assertNotIn("mcpServers", load_json(".codex-plugin", "plugin.json"))

    def test_codex_assets_exist(self):
        ui = load_json(".codex-plugin", "plugin.json")["interface"]
        for key in ("composerIcon", "composerIconDark", "logo", "logoDark"):
            with self.subTest(key=key):
                self.assertTrue(os.path.isfile(os.path.join(ROOT, ui[key])))


class ReadmeTest(unittest.TestCase):
    def test_lists_every_skill(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as fh:
            listed = sorted(set(re.findall(r"\]\(skills/([\w-]+)/SKILL\.md\)", fh.read())))
        self.assertEqual(listed, skill_names())


class SkillContentsTest(unittest.TestCase):
    def test_the_schema_adds_no_eval_settings(self):
        # Setup commands are the only advanced setting OpenAX offers. Ask before adding another.
        with open(os.path.join(SKILLS, "openax", "schema", "bundle.v1.json"), encoding="utf-8") as fh:
            fields = json.load(fh)["properties"]["evals"]["items"]["properties"]
        self.assertEqual(set(fields), {"key", "id", "name", "surface", "covers", "prompts", "criteria", "fail_criteria",
                                       "agents", "start", "clis", "mcps", "tags"})
        self.assertEqual(set(fields["start"]["properties"]), {"setup_commands"})

    def test_skills_ship_no_tests(self):
        # Installs copy the whole skill folder; tests live in tests/scripts.
        for root, dirs, files in os.walk(SKILLS):
            for name in dirs + files:
                with self.subTest(path=os.path.relpath(os.path.join(root, name), ROOT)):
                    self.assertFalse(name == "tests" or name.startswith("test_") or name == "fixtures")

    @unittest.skipIf(sys.version_info < (3, 10), "needs sys.stdlib_module_names")
    def test_scripts_use_only_the_standard_library(self):
        allowed = set(sys.stdlib_module_names) | {"yaml"}  # PyYAML is optional, behind a try
        local = set()
        scripts = []
        for root, _dirs, files in os.walk(SKILLS):
            for name in files:
                if name.endswith(".py"):
                    local.add(name[:-3])
                    scripts.append(os.path.join(root, name))
        for path in scripts:
            with open(path, encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and not node.level:
                    names = [node.module or ""]
                else:
                    continue
                for module in names:
                    top = module.split(".")[0]
                    with self.subTest(file=os.path.relpath(path, ROOT), module=top):
                        self.assertIn(top, allowed | local)


if __name__ == "__main__":
    unittest.main()
