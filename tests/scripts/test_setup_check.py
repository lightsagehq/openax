"""Run from the repo root: python3 -I -m unittest discover -s tests/scripts

The fixtures are real `lightsage doctor -o json` outputs, one per machine state.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shlex
import stat
import subprocess
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "skills", "openax", "scripts", "setup_check.py")
FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "doctor")
AGENTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "agents")

spec = importlib.util.spec_from_file_location("setup_check", SCRIPT)
setup_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup_check)


def fixture(name):
    with open(os.path.join(FIXTURES, name)) as f:
        return f.read()


def with_cli(stdout, calls=None, agents=""):
    """Answers `lightsage doctor` with stdout and `lightsage agents` with agents."""
    def run(cmd):
        if calls is not None:
            calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 3, stdout=agents if cmd[1] == "agents" else stdout, stderr="")
    return run


def which(*found):
    return lambda name: f"/usr/local/bin/{name}" if name in found else None


def problem(result, agent="", check=None):
    for p in result["problems"]:
        if p["agent"] == agent and (check is None or p["check"] == check):
            return p
    raise AssertionError(f"no problem for {agent or check}: {result['problems']}")


def labels(p):
    return [o["label"] for o in p["options"]]


class FromDoctor(unittest.TestCase):
    def test_ready(self):
        r = setup_check.check(["claude-code"], which("lightsage"), with_cli(fixture("claude-ready.json")))
        self.assertEqual(r, {"runner": "cli", "ready": ["claude-code"], "problems": [], "runners": {"claude-code": "cli"}})

    def test_claude_code_goes_to_the_cli_first_with_its_own_login_as_a_fallback(self):
        calls = []
        r = setup_check.check(["claude-code", "codex"], which("lightsage", "claude"), with_cli(fixture("claude-not-signed-in.json"), calls))
        self.assertEqual(calls[0][:4], ["lightsage", "doctor", "--agents", "claude-code,codex"])
        self.assertEqual(r["ready"], [])
        claude = problem(r, "claude-code")
        self.assertEqual(labels(claude), ["Sign in with Claude", "Use your own Claude login on this machine (not isolated)",
                                          "Use an API key", "Skip Claude Code"])

    def test_local_claude_code_beside_cli_agents(self):
        calls = []
        ready = json.dumps({"ok": True, "checks": [{"name": "agent", "agent": "codex", "status": "ok"}]})
        r = setup_check.check(["claude-code", "codex"], which("lightsage", "claude"), with_cli(ready, calls), local=["claude-code"])
        self.assertEqual(calls[0][:4], ["lightsage", "doctor", "--agents", "codex"])
        self.assertEqual((r["ready"], r["runners"]), (["claude-code", "codex"], {"claude-code": "local", "codex": "cli"}))

    def test_claude_runs_on_a_subscription_and_opencode_is_still_asked_about(self):
        r = setup_check.check(["claude-code", "codex", "opencode"], which("lightsage", "claude"), with_cli(fixture("subscription-only.json")))
        self.assertEqual((r["ready"], r["runners"]), (["claude-code"], {"claude-code": "cli"}))
        self.assertEqual([p["agent"] for p in r["problems"]], ["codex", "opencode"], "doctor calls OpenCode optional, but the user picked it")
        codex = problem(r, "codex")
        self.assertEqual(codex["question"], "Codex isn't signed in.")
        self.assertEqual(labels(codex), ["Sign in with ChatGPT", "Use an API key", "Skip Codex"])
        self.assertEqual(labels(problem(r, "opencode")), ["Sign in with ChatGPT", "Use an API key", "Skip OpenCode"])

    def test_a_failed_test_run_is_asked_about_for_every_picked_agent(self):
        # doctor 0.13.0 on a free ChatGPT plan, which can't run the default gpt-6-1-terra.
        refused = "The 'gpt-6.1-terra' model is not supported when using Codex with a ChatGPT account."
        checks = [{"name": "docker", "status": "ok"}, {"name": "image", "status": "ok"},
                  {"name": "agent", "agent": "claude-code", "status": "ok"}, {"name": "agent", "agent": "codex", "status": "ok"},
                  {"name": "agent", "agent": "opencode", "status": "ok", "optional": True},
                  {"name": "agent", "agent": "pi", "status": "ok", "optional": True},
                  {"name": "test_run", "agent": "claude-code", "status": "ok"},
                  {"name": "test_run", "agent": "codex", "status": "failed", "message": f"codex:gpt-6-1-terra: {refused}"},
                  {"name": "test_run", "agent": "opencode", "status": "failed", "optional": True, "message": f"opencode:gpt-6-1-terra: {refused}"},
                  {"name": "test_run", "agent": "pi", "status": "failed", "optional": True, "message": f"pi:gpt-6-1-terra: Codex error: {refused}"}]
        r = setup_check.check(["claude-code", "codex", "opencode", "pi"], which("lightsage"), with_cli(json.dumps({"ok": False, "checks": checks})))
        self.assertEqual(r["ready"], ["claude-code"])
        self.assertEqual([(p["agent"], p["check"]) for p in r["problems"]], [("codex", "test_run"), ("opencode", "test_run"), ("pi", "test_run")])
        self.assertEqual(labels(problem(r, "pi")), ["Try again", "Skip Pi"])
        self.assertIn(refused, problem(r, "pi")["question"])

    def test_checks_for_agents_the_user_didnt_pick_are_left_out(self):
        checks = [{"name": "docker", "status": "ok"}, {"name": "agent", "agent": "claude-code", "status": "ok"},
                  {"name": "agent", "agent": "pi", "status": "missing", "optional": True, "message": "Pi isn't signed in"},
                  {"name": "test_run", "agent": "pi", "status": "failed", "optional": True, "message": "no login"}]
        r = setup_check.check(["claude-code"], which("lightsage"), with_cli(json.dumps({"ok": True, "checks": checks})))
        self.assertEqual((r["ready"], r["problems"]), (["claude-code"], []))

    def test_claude_not_signed_in_offers_the_subscription_first(self):
        # Without `claude` installed, the CLI runs Claude Code.
        r = setup_check.check(["claude-code", "codex"], which("lightsage"), with_cli(fixture("claude-not-signed-in.json")))
        self.assertEqual(r["ready"], [])
        claude = problem(r, "claude-code")
        self.assertEqual(claude["question"], "Claude Code isn't signed in.")
        self.assertEqual(labels(claude), ["Sign in with Claude", "Use an API key", "Skip Claude Code"])
        self.assertIn("ANTHROPIC_API_KEY", claude["options"][1]["description"])
        self.assertIn("never paste it in this chat", claude["options"][1]["description"])

    def test_docker_off_blocks_every_agent(self):
        r = setup_check.check(["claude-code", "codex"], which("lightsage"), with_cli(fixture("docker-off.json")))
        self.assertEqual(r["ready"], [])
        docker = problem(r, check="docker")
        self.assertEqual(labels(docker), ["Start Docker", "Run on this machine (not isolated)"])
        self.assertIn("colima start", docker["options"][0]["description"])
        self.assertFalse([p for p in r["problems"] if p["check"] == "image"], "a skipped image check isn't a problem")

    def test_installing_and_updating_work_without_homebrew(self):
        script = "lightsage-cli/main/scripts/install.sh | bash"
        install = problem(setup_check.check(["codex"], which(), with_cli("")), check="cli")
        self.assertEqual(install["status"], "missing")
        self.assertIn("brew install lightsagehq/tools/lightsage", install["options"][0]["description"])
        self.assertIn(script, install["options"][0]["description"])
        update = problem(setup_check.check(["codex"], which("lightsage"), with_cli("unknown command")), check="cli")
        self.assertEqual(update["status"], "failed")
        self.assertIn(script, update["options"][0]["description"])

    def test_a_cli_the_install_script_left_off_path_is_found(self):
        found = which(os.path.expanduser("~/.local/bin/lightsage"))
        p = problem(setup_check.check(["codex"], found, with_cli("")), check="cli")
        self.assertEqual((p["status"], labels(p)), ("not_on_path", ["Add it to PATH", "Run on this machine (not isolated)"]))
        self.assertIn(".local/bin:$PATH", p["options"][0]["description"])

    def test_docker_not_installed_says_to_install_it(self):
        # doctor's text when there's no docker binary (lightsage-cli runner/docker and commands/doctor).
        report = json.dumps({"ok": False, "checks": [
            {"name": "docker", "status": "missing",
             "message": "Docker isn't installed. Install Docker Desktop: https://docs.docker.com/get-docker/",
             "fix": "Install Docker Desktop (https://docs.docker.com/get-docker/) or OrbStack, or run "
                    "`brew install colima docker && colima start`, then run lightsage doctor again"},
            {"name": "image", "status": "skipped", "message": "Needs Docker first"}]})
        r = setup_check.check(["claude-code"], which("lightsage"), with_cli(report))
        docker = problem(r, check="docker")
        self.assertEqual(docker["question"], "Docker isn't installed. The Lightsage CLI runs each agent in a Docker container.")
        self.assertEqual(labels(docker), ["Install Docker", "Run on this machine (not isolated)"])
        self.assertIn("brew install colima docker", docker["options"][0]["description"])
        self.assertNotIn("Start", docker["options"][0]["description"])

    def test_missing_image_offers_the_pull_command(self):
        r = setup_check.check(["claude-code"], which("lightsage"), with_cli(fixture("image-missing.json")))
        self.assertEqual(r["ready"], [])
        image = problem(r, check="image")
        self.assertIn("docker pull ghcr.io/lightsagehq/lightsage-runtime:does-not-exist", image["options"][0]["description"])

    def test_quota_failure_takes_the_agent_out_of_ready(self):
        calls = []
        r = setup_check.check(["claude-code", "codex"], which("lightsage"), with_cli(fixture("codex-quota.json"), calls), test_run=True)
        self.assertEqual(calls[0], ["lightsage", "doctor", "--agents", "claude-code,codex", "-o", "json", "--test-run"])
        self.assertEqual(r["ready"], ["claude-code"])
        codex = problem(r, "codex")
        self.assertEqual(codex["status"], "failed")
        self.assertIn("out of quota", codex["question"])
        self.assertEqual(len(r["problems"]), 1)

    def test_a_test_run_that_times_out_isnt_a_login_problem(self):
        # doctor's text when the container run fails before the agent answers (commands/doctor testRunCheck).
        report = json.dumps({"ok": False, "checks": [
            {"name": "docker", "status": "ok", "message": "Docker is running"},
            {"name": "agent", "agent": "claude-code", "status": "ok", "message": "Claude Code can sign in"},
            {"name": "test_run", "agent": "claude-code", "status": "failed",
             "message": "claude-code:claude-sonnet-5-5: the run timed out after 120s"}]})
        r = setup_check.check(["claude-code"], which("lightsage"), with_cli(report), test_run=True)
        self.assertEqual(r["ready"], [])
        claude = problem(r, "claude-code")
        self.assertEqual(claude["check"], "test_run")
        self.assertTrue(claude["question"].startswith("Claude Code is signed in, but its test run failed: "))
        self.assertIn("timed out", claude["question"])
        self.assertEqual(labels(claude), ["Try again", "Skip Claude Code"])

    def test_doctor_that_never_finishes_still_prints_a_problem(self):
        def hangs(cmd):
            raise subprocess.TimeoutExpired(cmd, setup_check.doctor_timeout(cmd))
        r = setup_check.check(["claude-code", "codex"], which("lightsage", "claude"), hangs, test_run=True)
        self.assertEqual(r["ready"], [])
        cli = problem(r, check="cli")
        self.assertIn("didn't finish in 420 seconds", cli["message"])
        self.assertEqual(labels(cli), ["Try again", "Run on this machine (not isolated)"])

    def test_the_timeout_allows_each_test_run(self):
        self.assertEqual(setup_check.doctor_timeout(["lightsage", "doctor", "--agents", "claude-code", "-o", "json"]), 120)
        self.assertEqual(setup_check.doctor_timeout(
            ["lightsage", "doctor", "--agents", "claude-code,codex,opencode", "-o", "json", "--test-run"]), 120 + 3 * 150)

    def test_a_cli_without_doctor_offers_claude_codes_own_login(self):
        def old(cmd):
            return subprocess.CompletedProcess(cmd, 1, stdout="", stderr='Error: unknown command "doctor" for "lightsage"')
        r = setup_check.check(["claude-code", "codex"], which("lightsage", "claude"), old)
        self.assertEqual(r["ready"], [])  # running on this machine isn't isolated, so the user picks it
        cli = problem(r, check="cli")
        self.assertIn("unknown command", cli["message"])
        self.assertEqual(labels(cli), ["Update the Lightsage CLI", "Use your own Claude login on this machine (not isolated)",
                                       "Run on this machine (not isolated)"])
        r = setup_check.check(["claude-code", "codex"], which("lightsage", "claude"), old, local=["claude-code"])
        self.assertEqual((r["ready"], r["runners"]), (["claude-code"], {"claude-code": "local"}))


class AllFourAgents(unittest.TestCase):
    def test_opencode_and_pi_sign_in_options(self):
        report = json.dumps({"ok": False, "checks": [
            {"name": "docker", "status": "ok"}, {"name": "image", "status": "ok"},
            {"name": "agent", "agent": "opencode", "status": "missing", "message": "OpenCode isn't signed in"},
            {"name": "agent", "agent": "pi", "status": "missing", "message": "Pi isn't signed in"}]})
        r = setup_check.check(["opencode", "pi"], which("lightsage"), with_cli(report))
        for agent, login in (("opencode", "opencode auth login"), ("pi", "/login")):
            p = problem(r, agent)
            self.assertEqual(labels(p), ["Sign in with ChatGPT", "Use an API key", f"Skip {setup_check.NAMES[agent]}"])
            self.assertIn(login, p["options"][0]["description"])
            self.assertIn("never your Claude login", p["question"])
            self.assertIn("OPENROUTER_API_KEY", p["options"][1]["description"])

    def test_lists_the_models_each_ready_agent_can_run(self):
        with open(os.path.join(AGENTS, "openai-key-only.json")) as f:
            agents = f.read()
        r = setup_check.check(["codex", "opencode"], which("lightsage"), with_cli(fixture("claude-ready.json"), agents=agents))
        self.assertEqual(r["ready"], [])  # the doctor fixture has only Claude Code ready
        ready = json.dumps({"ok": True, "checks": [{"name": "agent", "agent": a, "status": "ok"} for a in ("codex", "opencode", "pi")]})
        r = setup_check.check(["codex", "opencode", "pi"], which("lightsage"), with_cli(ready, agents=agents))
        self.assertIn("gpt-6-1-terra", r["models"]["opencode"])
        self.assertNotIn("claude-sonnet-5-5", r["models"]["pi"])

    def test_a_chosen_model_its_logins_cant_run(self):
        with open(os.path.join(AGENTS, "openai-key-only.json")) as f:
            agents = f.read()
        ready = json.dumps({"ok": True, "checks": [{"name": "agent", "agent": a, "status": "ok"} for a in ("opencode", "pi")]})
        calls = []
        r = setup_check.check(["opencode:gpt-6-1-terra", "pi:claude-opus-5-5"], which("lightsage"), with_cli(ready, calls, agents))
        self.assertEqual(calls[0][:4], ["lightsage", "doctor", "--agents", "opencode,pi"])
        self.assertEqual(r["ready"], ["opencode"])
        pi = problem(r, "pi", "model")
        self.assertIn("ANTHROPIC_API_KEY", pi["question"])
        self.assertEqual(labels(pi), ["Add the login it needs", "Pick another model", "Skip Pi"])
        self.assertIn("gpt-", pi["options"][1]["description"])


class OtherVendorModels(unittest.TestCase):
    def test_out_of_quota_default_offers_models_on_other_logins(self):
        with open(os.path.join(AGENTS, "anthropic-and-openai-keys.json")) as f:
            agents = f.read()
        report = json.dumps({"ok": False, "checks": [
            {"name": "agent", "agent": "opencode", "status": "ok"},
            {"name": "test_run", "agent": "opencode", "status": "failed", "message": "quota exceeded", "fix": "out of quota"}]})
        r = setup_check.check(["opencode"], which("lightsage"), with_cli(report, agents=agents), test_run=True)
        p = problem(r, "opencode")
        self.assertEqual(p["options"][0]["label"], "Use another model")
        self.assertIn("claude-sonnet-5-5", p["options"][0]["description"])


class WithoutTheCLI(unittest.TestCase):
    def never_run(self, cmd):
        raise AssertionError(f"ran {cmd}")

    def test_even_claude_code_alone_offers_the_cli_first(self):
        r = setup_check.check(["claude-code"], which("claude"), self.never_run)
        self.assertEqual(r["ready"], [])
        cli = problem(r, check="cli")
        self.assertEqual(labels(cli), ["Install the Lightsage CLI (recommended)", "Run on this machine (not isolated)"])
        self.assertIn("read any file you can", cli["options"][1]["description"])

    def test_local_runs_every_installed_agent_without_the_cli(self):
        r = setup_check.check(["claude-code", "codex", "opencode:gpt-6-1-terra", "pi"], which("lightsage", "claude", "codex", "opencode"),
                              self.never_run, local=[])
        self.assertEqual(r["ready"], ["claude-code", "codex", "opencode"])
        self.assertEqual(set(r["runners"].values()), {"local"})
        pi = problem(r, "pi", "installed")
        self.assertEqual(labels(pi), ["Install Pi", "Skip Pi"])
        self.assertIn("pi-web-access", pi["options"][0]["description"])

    def test_local_pi_needs_its_web_search_extension(self):
        def pi_list(packages):
            return lambda cmd: subprocess.CompletedProcess(cmd, 0, stdout=packages, stderr="")
        r = setup_check.check(["pi"], which("pi"), pi_list("No packages installed.\n"), local=[])
        self.assertEqual(r["ready"], [])
        pi = problem(r, "pi", "extension")
        self.assertEqual(labels(pi), ["Install pi-web-access", "Skip Pi"])
        self.assertIn("pi install npm:pi-web-access", pi["options"][0]["description"])
        r = setup_check.check(["pi"], which("pi"), pi_list("User packages:\n  npm:pi-web-access\n"), local=[])
        self.assertEqual((r["ready"], r["problems"]), (["pi"], []))

    def test_a_local_agent_that_fails_its_test_prompt_isnt_ready(self):
        asked = []

        def tester(agent, model):
            asked.append((agent, model))
            return {"claude-code": "out_of_usage", "codex": "signed_out", "opencode": "failed"}.get(agent)
        r = setup_check.check(["claude-code:claude-opus-5-5", "codex", "opencode", "pi"], which("claude", "codex", "opencode", "pi"),
                              lambda cmd: subprocess.CompletedProcess(cmd, 0, stdout="npm:pi-web-access", stderr=""),
                              test_run=True, local=[], tester=tester)
        self.assertEqual(sorted(asked), [("claude-code", "claude-opus-5-5"), ("codex", ""), ("opencode", ""), ("pi", "")])
        self.assertEqual((r["ready"], r["runners"]), (["pi"], {"pi": "local"}))
        self.assertNotIn("untested", r)
        claude, codex, opencode = (problem(r, a) for a in ("claude-code", "codex", "opencode"))
        self.assertEqual((claude["status"], labels(claude)), ("out_of_usage", ["Try again", "Skip Claude Code"]))
        self.assertEqual((codex["status"], labels(codex)), ("signed_out", ["Sign in to Codex", "Skip Codex"]))
        self.assertEqual((opencode["status"], labels(opencode)), ("failed", ["Try again", "Sign in to OpenCode", "Try another model", "Skip OpenCode"]))

    def test_try_another_local_model_only_marks_the_tested_model_ready(self):
        for agent, success in [
            ("opencode", {"type": "text", "part": {"text": "OK"}}),
            ("pi", {"type": "message_end", "message": {"role": "assistant", "content": [{"type": "text", "text": "OK"}]}}),
        ]:
            with self.subTest(agent=agent), tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"PATH": d}):
                path = os.path.join(d, agent)
                with open(path, "w") as f:
                    f.write(f"""#!/bin/sh
if [ "$1" = list ]; then echo pi-web-access; exit 0; fi
while [ "$#" -gt 1 ]; do
    if [ "$1" = --model ] && [ "$2" = openai/gpt-5 ]; then
        echo '{json.dumps(success)}'
        exit 0
    fi
    shift
done
echo 'No API key found for the selected model' >&2
exit 1
""")
                os.chmod(path, 0o700)
                for choice in [agent, f"{agent}:unavailable"]:
                    report = setup_check.check([choice], local=[], test_run=True)
                    self.assertEqual(report["ready"], [])
                    self.assertIn("Try another model", labels(problem(report, agent)))
                report = setup_check.check([f"{agent}:openai/gpt-5"], local=[], test_run=True)
                self.assertEqual(report["runners"], {agent: "local"})
                self.assertEqual(report["problems"], [])

    def test_without_a_test_prompt_local_agents_are_listed_as_untested(self):
        r = setup_check.check(["codex"], which("codex"), self.never_run, local=[])
        self.assertEqual((r["ready"], r["untested"]), (["codex"], ["codex"]))

    def test_the_test_prompt_runs_the_agents_own_cli(self):
        for script, expected in (
                ('echo \'{"type":"item.completed","item":{"type":"agent_message","text":"OK"}}\'', None),
                ("echo 'Error: Not logged in. Run `codex login`.'; exit 1", "signed_out"),
                ("exit 0", "failed"), ("exit 7", "failed"),
                ("echo 'Usage limit reached'; exit 1", "out_of_usage")):
            with self.subTest(script), tempfile.TemporaryDirectory() as d:
                path = os.path.join(d, "codex")
                with open(path, "w") as f:
                    f.write(f"#!/bin/sh\ncat > /dev/null\n{script}\n")
                os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
                with mock.patch.dict(os.environ, {"PATH": d + os.pathsep + os.environ["PATH"]}):
                    self.assertEqual(setup_check.local_test("codex"), expected)

    def test_claude_five_hour_limit_is_a_usage_problem(self):
        message = "You've hit your 5-hour limit · resets 6am (Asia/Singapore) · out of usage credits"
        for events in [
            [{"type": "assistant", "error": "rate_limit", "message": {"content": []}}],
            [{"type": "result", "is_error": True, "result": message}],
        ]:
            with self.subTest(events=events), tempfile.TemporaryDirectory() as d:
                path = os.path.join(d, "claude")
                with open(path, "w") as f:
                    f.write("#!/bin/sh\n")
                    for event in events:
                        f.write(f"printf '%s\\n' {shlex.quote(json.dumps(event))}\n")
                    f.write("exit 1\n")
                os.chmod(path, 0o700)
                with mock.patch.dict(os.environ, {"PATH": d}):
                    result = setup_check.check(["claude-code"], local=[], test_run=True)
                failure = problem(result, "claude-code")
                self.assertEqual(failure["status"], "out_of_usage")
                self.assertEqual(labels(failure), ["Try again", "Skip Claude Code"])

    def test_codex_reconnect_needs_a_completed_turn_and_successful_exit(self):
        retry = {"type": "error", "message": "Reconnecting... 1/5"}
        answer = {"type": "item.completed", "item": {"type": "agent_message", "text": "OK"}}
        done = {"type": "turn.completed"}
        for ending, code, expected in [
            ([done], 0, None),
            ([], 0, "failed"),
            ([{"type": "turn.failed"}], 0, "failed"),
            ([done], 1, "failed"),
        ]:
            with self.subTest(ending=ending, code=code), tempfile.TemporaryDirectory() as d:
                path = os.path.join(d, "codex")
                with open(path, "w") as f:
                    f.write("#!/bin/sh\n")
                    for event in [retry, answer, *ending]:
                        f.write(f"echo '{json.dumps(event)}'\n")
                    f.write(f"exit {code}\n")
                os.chmod(path, 0o700)
                with mock.patch.dict(os.environ, {"PATH": d}):
                    self.assertEqual(setup_check.local_test("codex"), expected)

    def test_failed_probes_keep_other_results_and_provider_output_private(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"PATH": d}):
            for name, script in {
                "claude": """#!/bin/sh
echo '{"type":"result","is_error":false,"result":"OK"}'
""",
                "codex": "#!/missing-openax-test-interpreter",
                "opencode": "#!/bin/sh\necho 'Incorrect API key provided: dummy-private-value' >&2\nexit 1",
            }.items():
                path = os.path.join(d, name)
                with open(path, "w") as f:
                    f.write(script + "\n")
                os.chmod(path, 0o700)
            result = setup_check.check(["codex", "claude-code", "opencode"], local=[], test_run=True)
        self.assertEqual(result["ready"], ["claude-code"])
        self.assertEqual(problem(result, "codex")["status"], "launch_failed")
        self.assertEqual(problem(result, "opencode")["status"], "signed_out")
        self.assertNotIn("dummy-private-value", json.dumps(result))

    def test_unreadable_provider_events_preserve_other_probe_results(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"PATH": d}):
            for binary, event in {
                "opencode": '{"type":"text","part":{"text":"OK"}}',
                "codex": '{"type":"turn.failed","error":{"data":"upstream unavailable"}}',
                "claude": '[]',
            }.items():
                path = os.path.join(d, binary)
                with open(path, "w") as f:
                    f.write(f"#!/bin/sh\necho '{event}'\n")
                os.chmod(path, 0o700)
            result = setup_check.check(["claude-code", "codex", "opencode"], local=[], test_run=True)
        self.assertEqual(result["ready"], ["opencode"])
        self.assertEqual(problem(result, "codex")["status"], "failed")
        self.assertEqual(problem(result, "claude-code")["status"], "failed")
        self.assertNotIn("upstream unavailable", json.dumps(result))

    def test_reads_why_each_agent_failed(self):
        # Real output from signed-out agents, trimmed; the usage limit is Codex's event with its own text.
        cases = {
            "Not logged in \u00b7 Please run /login": [{"type": "assistant", "error": "authentication_failed", "message": {"content": []}},
                                                   {"type": "result", "is_error": True, "result": "Not logged in \u00b7 Please run /login"},
                                                   {"type": "system", "subtype": "session_state_changed", "state": "idle"}],
            "Unexpected server error. Check server logs for details.": [
                {"type": "error", "error": {"name": "UnknownError", "data": {"message": "Unexpected server error. Check server logs for details."}}}],
            "You've hit your usage limit.": [{"type": "error", "message": "You've hit your usage limit."},
                                             {"type": "turn.failed", "error": {"message": "You've hit your usage limit."}}],
        }
        for expected, events in cases.items():
            self.assertEqual(setup_check.said("\n".join(json.dumps(e) for e in events)), expected)
        pi = '{"type":"session","version":3}\nNo API key found for the selected model.\n\nSee:\n  /usr/local/lib/pi/docs/models.md\n'
        self.assertEqual(setup_check.said(pi), "No API key found for the selected model.")

    def test_nothing_installed(self):
        r = setup_check.check(["claude-code"], which(), self.never_run)
        self.assertEqual(r["runner"], "none")
        self.assertEqual(r["ready"], [])
        problem(r, check="cli")


class LoadKeys(unittest.TestCase):
    def test_reads_export_lines_and_skips_the_rest(self):
        with tempfile.NamedTemporaryFile("w", suffix=".env", delete=False) as f:
            f.write("# Anthropic key\nexport ANTHROPIC_API_KEY='a-key'\nOPENAI_API_KEY=o-key\nexport EMPTY=\nnot a line\n")
        try:
            self.assertEqual(setup_check.load_keys(f.name), {"ANTHROPIC_API_KEY": "a-key", "OPENAI_API_KEY": "o-key"})
        finally:
            os.unlink(f.name)
        self.assertEqual(setup_check.load_keys("/nonexistent/agent-keys.env"), {})


class Choose(unittest.TestCase):
    def listing(self, *rows):
        return json.dumps([{"harness": h, "signedIn": signed, "logins": logins} for h, signed, logins in rows])

    def test_every_agent_is_offered_with_whether_its_signed_in(self):
        agents = self.listing(("claude-code", True, ["claude-subscription"]), ("codex", True, ["chatgpt"]),
                              ("opencode", True, ["anthropic-key", "chatgpt"]), ("pi", False, []))
        calls = []
        r = setup_check.choices(which("lightsage"), with_cli("", calls, agents))
        self.assertEqual(calls, [["lightsage", "agents", "-o", "json"]], "no doctor, no test run")
        self.assertEqual([(c["label"], c["description"], c["recommended"]) for c in r["choices"]], [
            ("Claude Code (recommended)", "Ready on your Claude login.", True),
            ("Codex (recommended)", "Ready on your ChatGPT login.", True),
            ("OpenCode", "Optional. Ready on your ChatGPT login.", False),
            ("Pi", "Optional. Needs a ChatGPT login or an API key (not a Claude plan).", False),
        ])

    def test_an_api_key_login_is_named(self):
        with open(os.path.join(AGENTS, "openai-key-only.json")) as f:
            r = setup_check.choices(which("lightsage"), with_cli("", agents=f.read()))
        self.assertEqual([c["description"] for c in r["choices"]][1:3],
                         ["Ready on your OpenAI API key.", "Optional. Ready on your OpenAI API key."])

    def test_without_the_cli_each_agent_says_what_it_runs_on(self):
        r = setup_check.choices(which(), with_cli(""))
        self.assertEqual([(c["agent"], c["description"]) for c in r["choices"]], [
            ("claude-code", "Runs on a Claude login or an Anthropic API key."),
            ("codex", "Runs on a ChatGPT login or an OpenAI API key."),
            ("opencode", "Optional. Runs on a ChatGPT login or an API key (not a Claude plan)."),
            ("pi", "Optional. Runs on a ChatGPT login or an API key (not a Claude plan)."),
        ], "without the CLI, nobody is told they need a login they may have")


if __name__ == "__main__":
    unittest.main()
