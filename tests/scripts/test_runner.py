from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "skills", "openax", "scripts")
sys.path.insert(0, SCRIPTS)

import normalize_trace  # noqa: E402
import run_agent  # noqa: E402

# A real Claude Code run (search, then a shell command), trimmed and with ids zeroed.
FIXTURE = os.path.join(HERE, "fixtures", "claude-stream.jsonl")
LOCAL = os.path.join(HERE, "fixtures", "local")
MCP = os.path.join(LOCAL, "mcp.json")


class RunnerTest(unittest.TestCase):
    def test_reads_a_recorded_claude_run(self):
        with tempfile.TemporaryDirectory() as out:
            summary = normalize_trace.normalize("claude", FIXTURE, out)
            with open(os.path.join(out, "trace.jsonl"), encoding="utf-8") as fh:
                events = [json.loads(line) for line in fh]
            with open(os.path.join(out, "answer.md"), encoding="utf-8") as fh:
                answer = fh.read()
        self.assertEqual([e["type"] for e in events], ["search", "command", "message"])
        self.assertEqual(events[0]["query"], "Resend Node.js SDK npm package official")
        self.assertEqual(events[0]["t"], 1.2)  # seconds since the run started
        self.assertEqual(events[1], {"t": events[1]["t"], "type": "command",
                                     "cmd": "echo resend > pkg.txt && cat pkg.txt", "error": False})
        self.assertIn("`resend`", answer)
        self.assertFalse(summary["error"])
        self.assertEqual(summary["turns"], 4)

    def test_answer_mode_only_searches_and_adds_the_ending(self):
        answer = run_agent.claude_command({"id": "AP-01", "mode": "answer", "prompt": "Which email API?"})["cmd"]
        build = run_agent.claude_command({"id": "QS-01", "mode": "build", "prompt": "Send an email.",
                                          "mcp_config": MCP})["cmd"]
        self.assertEqual(answer[answer.index("--allowedTools") + 1], "WebSearch,WebFetch")
        self.assertTrue(answer[2].endswith("End with the URLs you used."))
        self.assertEqual(build[2], "Send an email.")
        self.assertIn("Bash", build[build.index("--allowedTools") + 1])
        self.assertIn("--strict-mcp-config", build)
        for cmd in (answer, build):  # keeps Agent, and only its web-fetch subagent is off, so WebFetch is a tool
            self.assertEqual(cmd[cmd.index("--disallowedTools") + 1], "Agent(web-fetch)")
            self.assertNotIn("--tools", cmd)  # naming tools would drop Skill
        self.assertEqual(build[build.index("--mcp-config") + 1], MCP)
        self.assertNotIn("--model", build)

    def test_each_agent_gets_the_model_in_its_own_form(self):
        spec = {"id": "QS-01", "mode": "build", "prompt": "x", "model": "gpt-6-1-terra"}
        cmd = {a: run_agent.COMMANDS[a](spec)["cmd"] for a in ("codex", "opencode", "pi")}
        self.assertEqual([c[c.index("--model") + 1] for c in cmd.values()],
                         ["gpt-6.1-terra", "openai/gpt-6.1-terra", "gpt-6.1-terra"])
        claude = run_agent.claude_command(dict(spec, model="claude-opus-5-5"))["cmd"]
        self.assertEqual(claude[claude.index("--model") + 1], "claude-opus-5-5")

    def test_reads_recorded_codex_opencode_and_pi_runs(self):
        # Real runs from the Lightsage runtime image, with only an OpenAI key.
        expected = {"codex-answer": ("codex", ["message", "search", "message"]),
                    "opencode-build": ("opencode", ["file_write", "command", "message"]),
                    "pi-build": ("pi", ["file_write", "command", "message"])}
        for name, (reader, types) in expected.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as out:
                summary = normalize_trace.normalize(reader, os.path.join(LOCAL, name + ".jsonl"), out)
                with open(os.path.join(out, "trace.jsonl"), encoding="utf-8") as fh:
                    self.assertEqual([json.loads(line)["type"] for line in fh], types)
                with open(os.path.join(out, "answer.md"), encoding="utf-8") as fh:
                    self.assertIn("resend" if "answer" in name else "hello", fh.read())
                self.assertFalse(summary["error"])

    def test_failed_pages_commands_and_mcp_tools_are_errors(self):
        # Real runs: a missing page, a page that loads, two commands, then an MCP tool that works and one that fails.
        for name in ("claude", "codex", "opencode"):
            with self.subTest(name), tempfile.TemporaryDirectory() as out:
                normalize_trace.normalize(name, os.path.join(LOCAL, name + "-failures.jsonl"), out, ["lumen"])
                with open(os.path.join(out, "trace.jsonl"), encoding="utf-8") as fh:
                    events = [json.loads(line) for line in fh]
                pages = {e["url"].rsplit("/", 1)[1]: e["error"] for e in events if e["type"] == "fetch"}
                self.assertEqual(pages, {"nope-xyz": True, "introduction": False})
                tools = {(e["server"], e["tool"]): e["error"] for e in events if e["type"] == "tool_call"}
                self.assertEqual(tools, {("lumen", "count_sent"): False, ("lumen", "list_bounces"): True})
                commands = {e["cmd"]: e["error"] for e in events if e["type"] == "command"}
                self.assertTrue(next(err for cmd, err in commands.items() if "ls /nope-xyz" in cmd))
                if name != "codex":  # Codex has no timeout to set. Claude Code leaves the command running; OpenCode stops it.
                    self.assertEqual(commands["sleep 20"], name == "opencode")

    def test_a_loaded_skill_is_an_event(self):
        # Claude Code's and OpenCode's are from real runs. Pi reads the file instead.
        for name in ("claude", "opencode"):
            with self.subTest(name), open(os.path.join(LOCAL, name + "-skill.jsonl"), encoding="utf-8") as fh:
                events, _ = normalize_trace.READERS[name](fh.read().splitlines())
                self.assertEqual([(e["type"], e["name"], e["error"]) for e in events], [("skill", "resend", False)])
        start = {"type": "tool_execution_start", "toolCallId": "a", "toolName": "read"}
        reads = [dict(start, args={"path": "/w/.agents/skills/resend/" + name}) for name in ("SKILL.md", "references/x.md")]
        events, _ = normalize_trace.read_pi([json.dumps(r) for r in reads])
        self.assertEqual([(e["type"], e["name"]) for e in events], [("skill", "resend")])

    def test_a_refused_skill_is_an_error(self):
        blocks = [("assistant", {"type": "tool_use", "id": "a", "name": "Skill", "input": {"skill": "resend"}}),
                  ("user", {"type": "tool_result", "tool_use_id": "a", "is_error": True, "content": "Unknown skill: resend"})]
        events, _ = normalize_trace.read_claude([json.dumps({"type": kind, "message": {"content": [b]}}) for kind, b in blocks])
        self.assertEqual([(e["type"], e["error"]) for e in events], [("skill", True)])

    def test_finding_text_in_a_page_is_not_a_search(self):
        with open(os.path.join(LOCAL, "codex-find-in-page.jsonl"), encoding="utf-8") as fh:
            self.assertEqual(normalize_trace.read_codex(fh.read().splitlines())[0], [])

    def test_pi_trusts_a_folder_that_setup_wrote(self):
        spec = {"id": "QS-01", "mode": "build", "prompt": "x"}
        self.assertNotIn("--approve", run_agent.pi_command(spec)["cmd"])
        self.assertIn("--approve", run_agent.pi_command(dict(spec, start={"setup_commands": ["true"]}))["cmd"])

    def test_an_mcp_evals_own_server_needs_no_approval(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "mcp.json")
            with open(path, "w") as fh:
                json.dump({"mcpServers": {"lumen": {"command": "lumen-mcp"}, "lumen docs": {"url": "https://lumen.dev/mcp"}}}, fh)
            spec = {"id": "QS-01", "mode": "build", "prompt": "x", "mcp_config": path}
            claude, codex = run_agent.claude_command(spec)["cmd"], run_agent.codex_command(spec)["cmd"]
        self.assertEqual(claude[claude.index("--allowedTools") + 1].split(",")[-2:], ["mcp__lumen", "mcp__lumen_docs"])
        self.assertIn('mcp_servers.lumen.default_tools_approval_mode="approve"', codex)

    def test_codex_without_its_sandbox_is_a_run_error(self):
        with tempfile.TemporaryDirectory() as out:
            summary = normalize_trace.normalize("codex", os.path.join(LOCAL, "codex-no-sandbox.jsonl"), out)
        self.assertIn("sandbox", summary["error"])

    def test_an_agent_missing_from_runners_is_the_clis(self):
        # "Use another model" adds Pi to agents but not runners; cli_runs.py runs it, so this must not.
        with tempfile.TemporaryDirectory() as d:
            specs, brand = os.path.join(d, "specs.json"), os.path.join(d, "brand.json")
            with open(specs, "w") as fh:
                json.dump([{"id": "P-01", "agent": a, "mode": "answer", "prompt": "x"} for a in ("claude-code", "pi")], fh)
            with open(brand, "w") as fh:
                json.dump({"agents": ["claude-code", "pi"], "runners": {"claude-code": "local"}}, fh)
            import contextlib, io
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                run_agent.main([specs, "--brand", brand, "--dry-run"])
        lines = out.getvalue().splitlines()
        self.assertIn("Skipping 1 runs the Lightsage CLI runs (pi).", lines)
        self.assertEqual([json.loads(l)["agent"] for l in lines[1:]], ["claude-code"])
        import cli_runs
        self.assertEqual(cli_runs.agent_ids({"agents": ["claude-code", "pi"], "runners": {"claude-code": "local"}}), ["pi"])

    def test_without_brand_json_every_agent_runs_here(self):
        with tempfile.TemporaryDirectory() as d:
            specs = os.path.join(d, "specs.json")
            with open(specs, "w") as fh:
                json.dump([{"id": "P-01", "agent": a, "mode": "answer", "prompt": "x"} for a in ("claude-code", "pi")], fh)
            import contextlib, io
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                run_agent.main([specs, "--brand", os.path.join(d, "none.json"), "--dry-run"])
        self.assertEqual([json.loads(l)["agent"] for l in out.getvalue().splitlines()], ["claude-code", "pi"])

    def test_mcp_secrets_reach_codex_and_opencode(self):
        # mcp.md writes secrets as ${VAR}, which only Claude Code fills in itself.
        servers = {"mcpServers": {
            "lumen": {"type": "http", "url": "https://mcp.lumen.dev/mcp",
                      "headers": {"Authorization": "Bearer ${LUMEN_API_KEY}", "X-Client": "openax"}},
            "lumen-local": {"command": "npx", "args": ["-y", "@lumen/mcp"],
                            "env": {"LUMEN_API_KEY": "${LUMEN_API_KEY}", "LUMEN_REGION": "eu"}}}}
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "mcp.json")
            with open(path, "w") as fh:
                json.dump(servers, fh)
            spec = {"id": "MCP-01", "mode": "build", "prompt": "x", "mcp_config": path}
            os.environ["LUMEN_API_KEY"] = "lumen-secret"
            try:
                codex, opencode = run_agent.codex_command(spec), run_agent.opencode_command(spec)
            finally:
                del os.environ["LUMEN_API_KEY"]
        self.assertNotIn("lumen-secret", " ".join(codex["cmd"]))
        self.assertNotIn("${", " ".join(codex["cmd"]))
        self.assertIn('mcp_servers.lumen.env_http_headers={"Authorization" = "OPENAX_MCP_LUMEN_AUTHORIZATION"}', codex["cmd"])
        self.assertIn('mcp_servers.lumen.http_headers={"X-Client" = "openax"}', codex["cmd"])
        self.assertIn('mcp_servers.lumen-local.env_vars=["LUMEN_API_KEY"]', codex["cmd"])
        self.assertIn('mcp_servers.lumen-local.env={"LUMEN_REGION" = "eu"}', codex["cmd"])
        self.assertEqual(codex["env"], {"OPENAX_MCP_LUMEN_AUTHORIZATION": "Bearer lumen-secret", "LUMEN_API_KEY": "lumen-secret"})
        mcp = opencode["config"][1]["mcp"]
        self.assertEqual(mcp["lumen"]["headers"], {"Authorization": "Bearer {env:LUMEN_API_KEY}", "X-Client": "openax"})
        self.assertEqual(mcp["lumen-local"]["environment"], {"LUMEN_API_KEY": "{env:LUMEN_API_KEY}", "LUMEN_REGION": "eu"})

    def test_a_brand_json_from_before_the_rename_still_runs_claude_code_here(self):
        import cli_runs
        brand = {"agents": ["claude-code", "codex"], "runners": {"claude-code": "builtin", "codex": "cli"}}
        self.assertEqual(run_agent.runner_for(brand, "claude-code"), "local")
        self.assertEqual(cli_runs.agent_ids(brand), ["codex"])

    def test_a_local_pi_mcp_eval_is_skipped_not_run_without_its_server(self):
        with tempfile.TemporaryDirectory() as out:
            meta = run_agent.run_one({"id": "QS-02", "agent": "pi", "mode": "build", "prompt": "x", "mcp_config": "mcp.json"}, out)
            with open(os.path.join(out, "pi", "QS-02", "meta.json")) as fh:
                saved = json.load(fh)
        self.assertIn("MCP", meta["skipped"])
        self.assertEqual(saved, meta)
        self.assertNotIn("error", meta)

    def test_a_rerun_replaces_the_earlier_files(self):
        with tempfile.TemporaryDirectory() as out:
            stale = os.path.join(out, "pi", "QS-02", "files", "old.js")
            os.makedirs(os.path.dirname(stale))
            open(stale, "w").close()
            run_agent.run_one({"id": "QS-02", "agent": "pi", "mode": "build", "prompt": "x", "mcp_config": "mcp.json"}, out)
            self.assertFalse(os.path.exists(stale))

    def test_agent_works_in_the_temp_folder_not_the_callers(self):
        # OpenCode works in $PWD, so a run must set it; this fake opencode answers with its $PWD.
        with tempfile.TemporaryDirectory() as bin_dir, tempfile.TemporaryDirectory() as out:
            fake = os.path.join(bin_dir, "opencode")
            with open(fake, "w") as fh:
                fh.write('#!/bin/sh\ncat >/dev/null\nprintf \'{"type":"text","part":{"text":"%s"}}\\n\' "$PWD"\n')
            os.chmod(fake, 0o755)
            path = os.environ["PATH"]
            os.environ["PATH"] = bin_dir + os.pathsep + path
            try:
                meta = run_agent.run_one({"id": "QS-01", "agent": "opencode", "mode": "build", "prompt": "x"}, out)
            finally:
                os.environ["PATH"] = path
            with open(os.path.join(out, "opencode", "QS-01", "answer.md")) as fh:
                pwd = fh.read().strip()
        self.assertIn("openax-", os.path.basename(pwd))
        self.assertNotEqual(pwd, os.getcwd())
        self.assertEqual((meta["runner"], meta["isolation"]), ("local", "temp-folder"))

    def test_a_claude_run_never_sees_the_api_key(self):
        with tempfile.TemporaryDirectory() as bin_dir, tempfile.TemporaryDirectory() as out:
            fake = os.path.join(bin_dir, "claude")
            with open(fake, "w") as fh:
                fh.write('#!/bin/sh\nprintf \'{"type":"result","result":"key=%s"}\\n\' "$ANTHROPIC_API_KEY"\n')
            os.chmod(fake, 0o755)
            with mock.patch.dict(os.environ, {"PATH": bin_dir + os.pathsep + os.environ["PATH"], "ANTHROPIC_API_KEY": "k"}):
                run_agent.run_one({"id": "QS-01", "agent": "claude-code", "mode": "build", "prompt": "x"}, out)
            with open(os.path.join(out, "claude-code", "QS-01", "answer.md")) as fh:
                self.assertEqual(fh.read().strip(), "key=")

    def test_a_run_gets_no_keys_meant_for_other_work(self):
        # A fake agent and setup command write their environment's names; only the run's own keys get in.
        with tempfile.TemporaryDirectory() as bin_dir, tempfile.TemporaryDirectory() as out, \
                tempfile.TemporaryDirectory() as home:
            fake = os.path.join(bin_dir, "codex")
            with open(fake, "w") as fh:
                fh.write("#!/bin/sh\ncat >/dev/null\nenv | cut -d= -f1 | sort > agent-env.txt\n")
            os.chmod(fake, 0o755)
            keys = os.path.join(home, ".config", "lightsage", "agent-keys.env")
            os.makedirs(os.path.dirname(keys))
            with open(keys, "w") as fh:
                fh.write("# keys for the agents\nexport GROQ_API_KEY=k\n")
            mcp = os.path.join(home, "mcp.json")
            with open(mcp, "w") as fh:
                json.dump({"mcpServers": {"lumen": {"url": "https://mcp.lumen.dev/mcp",
                                                    "headers": {"Authorization": "Bearer ${LUMEN_API_KEY}"}}}}, fh)
            env = {"PATH": bin_dir + os.pathsep + os.environ["PATH"], "HOME": home,
                   "STRIPE_SECRET_KEY": "sk_live_x", "DATABASE_URL": "postgres://u:p@h/db", "AWS_SECRET_ACCESS_KEY": "a",
                   "OPENAI_API_KEY": "o", "GROQ_API_KEY": "g", "LUMEN_API_KEY": "l", "CLAUDECODE": "1", "LC_ALL": "en_US.UTF-8"}
            spec = {"id": "WF-01", "agent": "codex", "mode": "build", "prompt": "x", "mcp_config": mcp,
                    "start": {"setup_commands": ["env | cut -d= -f1 | sort > setup-env.txt"]}}
            with mock.patch.dict(os.environ, env, clear=True):
                run_agent.run_one(spec, out)
            files = os.path.join(out, "codex", "WF-01", "files")
            with open(os.path.join(files, "agent-env.txt")) as fh:
                agent = set(fh.read().split())
            with open(os.path.join(files, "setup-env.txt")) as fh:
                setup = set(fh.read().split())
        for names in (agent, setup):
            self.assertTrue({"PATH", "HOME", "LC_ALL", "LUMEN_API_KEY"} <= names)
            self.assertFalse({"STRIPE_SECRET_KEY", "DATABASE_URL", "AWS_SECRET_ACCESS_KEY", "CLAUDECODE"} & names)
        self.assertTrue({"OPENAI_API_KEY", "GROQ_API_KEY"} <= agent)  # Codex's login, and the agent keys file
        self.assertFalse({"OPENAI_API_KEY", "GROQ_API_KEY"} & setup)

    def test_each_agent_keeps_only_its_own_login(self):
        env = {"HOME": "/nowhere", "ANTHROPIC_API_KEY": "a", "OPENAI_API_KEY": "o", "EXA_API_KEY": "e",
               "CLAUDE_CONFIG_DIR": "/c", "TAVILY_API_KEY": "t"}
        with mock.patch.dict(os.environ, env, clear=True):
            got = {agent: set(run_agent.run_env({}, agent)) - {"HOME"} for agent in run_agent.LOGIN_ENV}
        self.assertEqual(got["claude-code"], {"CLAUDE_CONFIG_DIR"})  # never the API key over the user's login
        self.assertEqual(got["codex"], {"OPENAI_API_KEY"})
        self.assertEqual(got["opencode"], {"ANTHROPIC_API_KEY", "OPENAI_API_KEY", "EXA_API_KEY"})
        self.assertEqual(got["pi"], {"ANTHROPIC_API_KEY", "OPENAI_API_KEY", "EXA_API_KEY", "TAVILY_API_KEY"})

    def test_runs_leave_out_the_users_own_setup(self):
        cmd = run_agent.claude_command({"id": "AP-01", "mode": "answer", "prompt": "Which email API?"})["cmd"]
        self.assertEqual(cmd[cmd.index("--setting-sources") + 1], "project,local")
        self.assertIn("--strict-mcp-config", cmd)
        self.assertEqual(json.loads(cmd[cmd.index("--mcp-config") + 1]), {"mcpServers": {}})

    def test_a_killed_run_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = os.path.join(tmp, "bin", "claude")
            os.makedirs(os.path.dirname(fake))
            with open(fake, "w") as fh:
                fh.write("#!/bin/sh\nhead -n 3 %s\nexit 143\n" % FIXTURE)
            os.chmod(fake, 0o755)
            path = os.environ["PATH"]
            os.environ["PATH"] = os.path.dirname(fake) + os.pathsep + path
            try:
                meta = run_agent.run_one({"id": "AP-01", "mode": "answer", "prompt": "Which email API?"}, os.path.join(tmp, "out"))
            finally:
                os.environ["PATH"] = path
        self.assertEqual(meta["exit_code"], 143)
        self.assertEqual(meta["error"], "exited with code 143")


if __name__ == "__main__":
    unittest.main()
