"""Run from the repo root: python3 -I -m unittest discover -s tests/scripts

The session fixture is a real `lightsage check --full` run on Claude Code and Pi.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "skills", "openax", "scripts", "cli_runs.py")
SESSION = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "cli-session")

spec = importlib.util.spec_from_file_location("cli_runs", SCRIPT)
cli_runs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli_runs)

BRAND = {"name": "Lumen Mail", "aliases": ["Lumen"], "domain": "lumen.dev",
         "competitors": [{"name": "Postmark", "domain": "postmarkapp.com"}, {"name": "Mailgun"}],
         "agents": ["claude-code", "pi", "codex"], "models": {"claude-code": "claude-opus-5-5", "pi": "gpt-6-1-terra"}}
SPECS = [
    {"id": "AP-01-1", "agent": "claude-code", "mode": "answer", "prompt": "Which email API should I use for receipts?"},
    {"id": "AP-01-1", "agent": "pi", "mode": "answer", "prompt": "Which email API should I use for receipts?"},
    {"id": "P-01", "agent": "claude-code", "mode": "answer", "prompt": "How do I verify a domain in Lumen?"},
    {"id": "QS-01", "agent": "claude-code", "mode": "build", "prompt": "Send a receipt with Lumen Mail."},
    {"id": "WF-01", "agent": "claude-code", "mode": "build", "prompt": "Add receipts to this app.",
     "start": {"setup_commands": ["npx create-next-app@latest ."]}},
    {"id": "QS-02", "agent": "claude-code", "mode": "build", "prompt": "Send a receipt with the Lumen MCP server.",
     "mcp_config": "MCP"},
]
EVALS = {"evals": [{"key": "QS-01", "name": "Send a receipt", "criteria": [{"text": "Uses the lumen package", "source": "x"}],
                    "fail_criteria": [{"text": "Hardcodes the API key", "source": "x"}]}]}


class Config(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.mcp = os.path.join(self.dir, "mcp.json")
        with open(self.mcp, "w") as f:
            json.dump({"mcpServers": {"lumen": {"command": "npx", "args": ["-y", "@lumen/mcp"], "env": {"LUMEN_KEY": "${LUMEN_KEY}"}}}}, f)
        self.specs = [dict(s, mcp_config=self.mcp) if s.get("mcp_config") else s for s in SPECS]

    def tearDown(self):
        shutil.rmtree(self.dir)

    def test_one_item_per_spec_on_every_agent(self):
        r = cli_runs.config(self.specs, BRAND, EVALS)
        cfg = r["config"]
        self.assertEqual(r["agents"], ["claude-code:claude-opus-5-5", "pi:gpt-6-1-terra", "codex"])
        self.assertEqual(cfg["agents"], ["claude-code:claude-opus-5-5", "pi:gpt-6-1-terra"], "the file takes only full agent IDs")
        self.assertEqual(cfg["competitors"], [{"name": "Postmark", "domain": "postmarkapp.com"}, "Mailgun"])
        self.assertEqual([p["id"] for p in cfg["prompts"]], ["ap-01-1", "p-01"])
        self.assertEqual([e["id"] for e in cfg["evals"]], ["qs-01", "wf-01", "qs-02"])
        self.assertEqual(r["ids"]["ap-01-1"], "AP-01-1")

    def test_prompts_end_like_the_local_runner_and_say_if_branded(self):
        prompts = {p["id"]: p for p in cli_runs.config(self.specs, BRAND, EVALS)["config"]["prompts"]}
        self.assertTrue(prompts["ap-01-1"]["text"].endswith(cli_runs.ANSWER_ENDING))
        self.assertFalse(prompts["ap-01-1"]["branded"])
        self.assertTrue(prompts["p-01"]["branded"])

    def test_a_docs_eval_in_answer_mode_is_still_an_eval(self):
        specs = [{"id": "QS-03", "agent": "claude-code", "mode": "answer", "prompt": "How do I retry a failed Lumen webhook?"}]
        evals = {"evals": [{"key": "QS-03", "name": "Retry a webhook", "criteria": [{"text": "Says retries back off"}]}]}
        cfg = cli_runs.config(specs, BRAND, evals)["config"]
        self.assertEqual(cfg["prompts"], [])
        self.assertEqual(cfg["evals"][0]["criteria"], ["Says retries back off"])
        self.assertTrue(cfg["evals"][0]["prompt"].endswith(cli_runs.ANSWER_ENDING))

    def test_criteria_come_from_the_eval(self):
        evals = {e["id"]: e for e in cli_runs.config(self.specs, BRAND, EVALS)["config"]["evals"]}
        self.assertEqual(evals["qs-01"]["criteria"], ["Uses the lumen package", "Pass only if it doesn't do this: Hardcodes the API key"])
        self.assertEqual(evals["qs-01"]["name"], "Send a receipt")

    def test_mcp_eval_names_the_server_and_only_env_names(self):
        cfg = cli_runs.config(self.specs, BRAND, EVALS)["config"]
        ev = {e["id"]: e for e in cfg["evals"]}["qs-02"]
        self.assertEqual(cfg["secrets"], ["LUMEN_KEY"])
        self.assertEqual(ev["kind"], "mcp")
        self.assertEqual(ev["mcp"], {"name": "lumen", "command": "npx -y @lumen/mcp", "env": ["LUMEN_KEY"]})

    def entry(self, *servers):
        with open(self.mcp, "w") as f:
            json.dump({"mcpServers": {f"s{n}": s for n, s in enumerate(servers)}}, f)
        return cli_runs.mcp_entry(self.mcp)

    def test_a_remote_mcp_server_gets_its_token(self):
        remote = {"type": "http", "url": "https://mcp.lumen.dev", "headers": {"Authorization": "Bearer ${LUMEN_API_KEY}"}}
        self.assertEqual(self.entry(remote), ({"name": "s0", "url": "https://mcp.lumen.dev", "tokenEnv": "LUMEN_API_KEY"}, ""))
        self.assertEqual(cli_runs.config(self.specs, BRAND, EVALS)["config"]["secrets"], ["LUMEN_API_KEY"])

    def test_mcp_servers_the_cli_cant_take_are_left_out_with_the_reason(self):
        url, local = {"type": "http", "url": "https://mcp.lumen.dev"}, {"command": "npx"}
        for servers in ([url], [dict(url, headers={"X-Key": "${K}"})], [local, local], [dict(local, env={"KEY": "${OTHER}"})],
                        [dict(url, headers={"Authorization": "Bearer ${K}", "X-Team": "${T}"})],
                        [dict(url, type="sse", headers={"Authorization": "Bearer ${K}"})]):
            self.assertTrue(self.entry(*servers)[1], servers)
        r = cli_runs.config(self.specs, BRAND, EVALS)
        self.assertEqual(list(r["cant_run"]), ["QS-02"])
        self.assertEqual([e["id"] for e in r["config"]["evals"]], ["qs-01", "wf-01"])

    @unittest.skipUnless(shutil.which("lightsage"), "needs the Lightsage CLI")
    def test_the_cli_accepts_the_config(self):
        remote = {"type": "http", "url": "https://mcp.lumen.dev", "headers": {"Authorization": "Bearer ${LUMEN_API_KEY}"}}
        path = os.path.join(self.dir, "lightsage.yaml")
        for server in ({"command": "npx", "args": ["-y", "@lumen/mcp"], "env": {"LUMEN_KEY": "${LUMEN_KEY}"}}, remote):
            self.entry(server)
            with open(path, "w") as f:
                json.dump(cli_runs.config(self.specs, BRAND, EVALS)["config"], f)
            result = cli_runs._validate(path)
            self.assertTrue(result.get("valid"), result)

    def test_claude_code_on_the_local_runner_is_left_out(self):
        brand = dict(BRAND, runners={"claude-code": "local", "pi": "cli"})
        self.assertEqual(cli_runs.config(self.specs, brand, EVALS)["agents"], ["pi:gpt-6-1-terra", "codex"])

    def run_config(self, specs, brand=BRAND):
        brand_path, specs_path, out = (os.path.join(self.dir, n) for n in ("brand.json", "specs.json", "lightsage.yaml"))
        for path, data in ((brand_path, brand), (specs_path, specs)):
            with open(path, "w") as f:
                json.dump(data, f)
        cli_runs.approval.save(specs_path, specs, "yes, run them", "")
        printed = io.StringIO()
        with mock.patch("shutil.which", return_value=None), contextlib.redirect_stdout(printed):
            cli_runs.main(["config", specs_path, "--brand", brand_path, "--evals", os.path.join(self.dir, "none.json"), "--out", out])
        return json.loads(printed.getvalue())["checks"]

    def test_check_names_every_agent_and_leaves_the_default_model_to_the_cli(self):
        checks = self.run_config([dict(SPECS[0], agent=a) for a in BRAND["agents"]])
        self.assertEqual(len(checks), 1)
        self.assertEqual(checks[0]["command"], "lightsage check --full --no-interactive -c lightsage.yaml --timeout 15 "
                                           "--agents claude-code:claude-opus-5-5,pi:gpt-6-1-terra,codex")
        with open(checks[0]["config"]) as f:
            self.assertNotIn("codex", json.load(f)["agents"])

    def test_the_cli_runs_exactly_the_approved_specs(self):
        specs = [dict(SPECS[0], agent=a) for a in BRAND["agents"]] + [dict(SPECS[3], agent=a) for a in ("claude-code", "pi")]
        ran = set()
        for check in self.run_config(specs):
            with open(check["config"]) as f:
                cfg = json.load(f)
            ran |= {(i["id"], a.partition(":")[0]) for i in cfg["prompts"] + cfg["evals"] for a in check["agents"]}
        self.assertEqual(ran, {(s["id"].lower(), s["agent"]) for s in specs})

    def test_setup_commands_become_the_evals_setup(self):
        evals = {e["id"]: e for e in cli_runs.config(self.specs, BRAND, EVALS)["config"]["evals"]}
        self.assertEqual(evals["wf-01"]["setup"], ["npx create-next-app@latest ."])
        self.assertNotIn("setup", evals["qs-01"])

    def test_a_cli_without_setup_gets_the_config_without_those_evals(self):
        cfg = cli_runs.config(self.specs, BRAND, EVALS)["config"]
        path = os.path.join(self.dir, "lightsage.yaml")
        old = lambda _path: {"valid": False, "issues": [{"message": 'Unknown key "setup"', "path": "evals.1", "severity": "error"}]}  # noqa: E731
        self.assertEqual(cli_runs.without_unsupported_setup(cfg, path, old), ["wf-01"])
        with open(path) as f:
            self.assertEqual([e["id"] for e in json.load(f)["evals"]], ["qs-01", "qs-02"])

    def test_a_cli_with_setup_keeps_every_eval(self):
        cfg = cli_runs.config(self.specs, BRAND, EVALS)["config"]
        new = lambda _path: {"valid": True, "issues": []}  # noqa: E731
        self.assertEqual(cli_runs.without_unsupported_setup(cfg, os.path.join(self.dir, "x.yaml"), new), [])
        self.assertEqual(len(cfg["evals"]), 3)


class Import(unittest.TestCase):
    def setUp(self):
        self.out = tempfile.mkdtemp()
        with open(os.path.join(self.out, cli_runs.IDS_FILE), "w") as f:
            json.dump({"ap-01-1": "AP-01-1", "qs-05": "QS-05"}, f)

    def tearDown(self):
        shutil.rmtree(self.out)

    def test_writes_the_local_runners_folders(self):
        cli_runs.main(["import", SESSION, "--out", self.out])
        build = os.path.join(self.out, "pi", "QS-05")
        for name in ("answer.md", "trace.jsonl", "raw.jsonl", "meta.json", "cli.json"):
            self.assertTrue(os.path.exists(os.path.join(build, name)), name)
        self.assertTrue(os.path.exists(os.path.join(build, "files", "webhook.sh")))
        with open(os.path.join(build, "meta.json")) as f:
            meta = json.load(f)
        self.assertEqual((meta["agent"], meta["model"], meta["runner"], meta["isolation"]),
                         ("pi", "claude-sonnet-5-5", "lightsage-cli", "docker"))
        self.assertNotIn("error", meta)
        with open(os.path.join(build, "trace.jsonl")) as f:
            types = [json.loads(line)["type"] for line in f]
        self.assertEqual(types, ["file_write", "command", "message"])

        answer = os.path.join(self.out, "claude-code", "AP-01-1", "answer.md")
        with open(answer) as f:
            self.assertIn("Paddle", f.read())

    def test_a_rerun_replaces_the_earlier_attempt(self):
        old = os.path.join(self.out, "pi", "QS-05")
        os.makedirs(os.path.join(old, "files"))
        with open(os.path.join(old, "files", "webhook.sh"), "w") as f:
            f.write("echo first attempt\n")
        with open(os.path.join(old, "files", "stale.txt"), "w") as f:
            f.write("x")
        cli_runs.main(["import", SESSION, "--out", self.out])
        self.assertFalse(os.path.exists(os.path.join(old, "files", "stale.txt")))
        with open(os.path.join(old, "files", "webhook.sh")) as f:
            self.assertNotIn("first attempt", f.read())
        with open(os.path.join(old, "meta.json")) as f:
            self.assertNotIn("error", json.load(f))

    def test_a_patch_that_doesnt_apply_is_an_error(self):
        session = os.path.join(self.out, "session")
        shutil.copytree(SESSION, session)
        run = os.path.join(session, "results", "experience.qs-05.pi_claude-sonnet-5-5.0")
        with open(os.path.join(run, "diff.patch"), "w") as f:
            f.write("--- a/missing.txt\n+++ b/missing.txt\n@@ -1 +1 @@\n-old\n+new\n")
        cli_runs.main(["import", session, "--out", self.out])
        with open(os.path.join(self.out, "pi", "QS-05", "meta.json")) as f:
            self.assertIn("files didn't copy", json.load(f)["error"])

    def test_a_run_whose_names_are_paths_is_refused(self):
        session = os.path.join(self.out, "session")
        shutil.copytree(SESSION, session)
        keep = os.path.join(self.out, "keep")
        os.makedirs(keep)
        result = os.path.join(session, "results", "experience.qs-05.pi_claude-sonnet-5-5.0", "result.json")
        with open(result) as f:
            data = json.load(f)
        for agent, item in (("..:x", "keep"), ("pi:x", "../../keep"), ("pi:x", "..")):
            data["run"].update(agent=agent, itemId=item)
            with open(result, "w") as f:
                json.dump(data, f)
            with contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(cli_runs.main(["import", session, "--out", self.out]), 1)
            self.assertIn("isn't a plain name", err.getvalue())
            self.assertTrue(os.path.isdir(keep))

    def test_files_are_the_setup_with_the_agents_changes(self):
        session = os.path.join(self.out, "session")
        shutil.copytree(SESSION, session)
        run = os.path.join(session, "results", "experience.qs-05.pi_claude-sonnet-5-5.0")
        with open(os.path.join(run, "setup.patch"), "w") as f:
            f.write("diff --git a/app/page.tsx b/app/page.tsx\nnew file mode 100644\n--- /dev/null\n+++ b/app/page.tsx\n"
                    "@@ -0,0 +1,2 @@\n+export default function Page() {\n+  return null; }\n")
        with open(os.path.join(run, "diff.patch"), "w") as f:
            f.write("diff --git a/app/page.tsx b/app/page.tsx\n--- a/app/page.tsx\n+++ b/app/page.tsx\n"
                    "@@ -1,2 +1,2 @@\n export default function Page() {\n-  return null; }\n+  return <Receipt />; }\n")
        cli_runs.main(["import", session, "--out", self.out])
        build = os.path.join(self.out, "pi", "QS-05")
        with open(os.path.join(build, "files", "app", "page.tsx")) as f:
            self.assertIn("<Receipt />", f.read())
        with open(os.path.join(build, "meta.json")) as f:
            self.assertNotIn("error", json.load(f))

    def test_trace_maps_search_fetch_and_mcp(self):
        events = [{"seq": 1, "type": "web_search", "query": "email api", "results": [{"url": "https://lumen.dev"}]},
                  {"seq": 2, "type": "web_fetch", "url": "https://lumen.dev/docs"},
                  {"seq": 2, "callId": "a", "type": "tool_call", "name": "mcp__lumen__send", "input": {}},
                  {"seq": 3, "callId": "a", "type": "mcp_call", "output": "sent", "server": "lumen", "tool": "send", "args": {}},
                  {"seq": 4, "type": "tool_call", "name": "Bash", "input": {"command": "ls"}},
                  {"seq": 5, "type": "tool_result", "output": "x"},
                  {"seq": 6, "type": "tool_call", "name": "file_change", "input": {"changes": [{"kind": "add", "path": "/workspace/send.js"}]}},
                  {"seq": 7, "type": "tool_call", "name": "apply_patch", "input": {"patchText": "*** Begin Patch\n*** Add File: send.js\n+x\n*** End Patch"}}]
        trace = cli_runs.trace(events)
        self.assertEqual([e["type"] for e in trace], ["search", "fetch", "tool_call", "file_write", "file_write"])
        self.assertEqual([e["path"] for e in trace[3:]], ["/workspace/send.js", "send.js"])
        self.assertTrue(cli_runs.trace(events)[1]["error"])

    def test_trace_marks_pages_and_commands_that_failed(self):
        # As the real CLI records them: a failed page has no `ok`, except Claude Code's, which is only in its result.
        events = [{"seq": 1, "callId": "a", "type": "tool_result", "output": "The server returned HTTP 404 Not Found.\n\nThe response"},
                  {"seq": 2, "callId": "a", "type": "web_fetch", "url": "https://lumen.dev/a", "ok": True},
                  {"seq": 3, "callId": "b", "type": "tool_result", "output": "Error: HTTP 404: Not Found", "isError": True},
                  {"seq": 4, "callId": "b", "type": "web_fetch", "url": "https://lumen.dev/b"},
                  {"seq": 5, "callId": "c", "type": "tool_result", "output": "# Docs\nThe server returned HTTP 404 when a key is wrong."},
                  {"seq": 6, "callId": "c", "type": "web_fetch", "url": "https://lumen.dev/c", "ok": True},
                  {"seq": 7, "type": "command", "cmd": "sleep 20", "output": "Command timed out after 2 seconds", "timedOut": True},
                  {"seq": 8, "type": "command", "cmd": "sleep 20", "exitCode": 0, "output": "(no output)\n\n<shell_metadata>\n"
                   "shell tool terminated command after exceeding timeout 2000 ms."},
                  {"seq": 9, "type": "command", "cmd": "ls", "exitCode": 0, "output": "a.txt"}]
        self.assertEqual([e["error"] for e in cli_runs.trace(events)], [True, True, False, True, True, False])

    def test_trace_shows_the_skills_loaded(self):
        # As the real CLI records Claude Code and OpenCode loading a skill, then one that isn't there.
        events = [{"seq": 1, "callId": "a", "type": "tool_call", "name": "Skill", "input": {"skill": "resend"}},
                  {"seq": 2, "callId": "a", "type": "tool_result", "output": "Launching skill: resend"},
                  {"seq": 3, "callId": "b", "type": "tool_call", "name": "skill", "input": {"name": "email"}},
                  {"seq": 4, "callId": "b", "type": "tool_result", "output": "not found", "isError": True},
                  {"seq": 5, "callId": "c", "type": "tool_call", "name": "read", "input": {"path": "/w/.agents/skills/resend/SKILL.md"}},
                  {"seq": 6, "callId": "d", "type": "tool_call", "name": "read", "input": {"path": "/w/README.md"}}]
        self.assertEqual([(e["type"], e["name"], e["error"]) for e in cli_runs.trace(events)],
                         [("skill", "resend", False), ("skill", "email", True), ("skill", "resend", False)])


if __name__ == "__main__":
    unittest.main()
