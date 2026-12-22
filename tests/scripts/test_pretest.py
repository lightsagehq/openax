"""pretest.py: tries each setup, asks each eval with no docs, and says what is left before a run."""

from __future__ import annotations

import contextlib
import io
import json
import os
import stat
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "skills", "openax", "scripts"))

import pretest  # noqa: E402

# Stands in for claude: fails when the prompt says so, and otherwise repeats its prompt and flags.
CLAUDE = """#!/usr/bin/env python3
import json, os, sys
prompt = sys.stdin.read()
open(os.environ["CALLS"], "a").write("x")
bad = "BROKEN" in prompt
print(json.dumps({"type": "result", "is_error": bad, "result": json.dumps([sys.argv[1:], prompt, os.listdir(".")])}))
sys.exit(1 if bad else 0)
"""


def ev(key, prompt="Send with Lumen.", *commands, **extra):
    return {"key": key, "prompts": [prompt], "start": {"setup_commands": list(commands)}, **extra}


class PretestTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ax = os.path.join(tmp.name, "ax")
        os.makedirs(os.path.join(self.ax, "setup"))
        self.calls = os.path.join(tmp.name, "calls")
        binary = os.path.join(tmp.name, "bin", "claude")
        os.makedirs(os.path.dirname(binary))
        with open(binary, "w") as fh:
            fh.write(CLAUDE)
        os.chmod(binary, os.stat(binary).st_mode | stat.S_IEXEC)
        path = os.pathsep.join([os.path.dirname(binary), os.environ["PATH"]])
        env = mock.patch.dict(os.environ, {"PATH": path, "CALLS": self.calls})
        env.start()
        self.addCleanup(env.stop)
        self.write("brand.json", {"agents": ["claude-code"], "models": {"claude-code": "claude-opus-5-5"}})

    def write(self, name, data):
        with open(os.path.join(self.ax, name), "w") as fh:
            fh.write(data if isinstance(data, str) else json.dumps(data))

    def run_it(self, cmd, *evals, args=(), **top):
        if evals:
            self.write("setup/evals.json", {"product": "Lumen", **top, "evals": list(evals)})
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = pretest.main([cmd, self.ax, *args])
        return code, out.getvalue()

    def grade(self, *args, **grades):
        self.write("grades.json", {key.replace("_", "-"): row for key, row in grades.items()})
        return self.run_it("grade", args=[os.path.join(self.ax, "grades.json"), *args])

    def test_setup_runs_without_the_agents_own_variables(self):
        # Installers skip their questions when they see these; the run's container has none, and no stray keys.
        with mock.patch.dict(os.environ, {"CLAUDECODE": "1", "CODEX_CI": "1", "STRIPE_SECRET_KEY": "sk", "LANG": "C"}):
            row = pretest.try_setup(ev("QS-01", "x", 'echo "[$CLAUDECODE$CODEX_CI$STRIPE_SECRET_KEY$LANG]" > seen.txt'))
        self.assertEqual(row["files"]["seen.txt"].strip(), "[C]")

    def evals(self):
        with open(os.path.join(self.ax, "setup", "evals.json")) as fh:
            return json.load(fh)["evals"]

    def saved(self):
        with open(os.path.join(self.ax, "setup", pretest.FILE)) as fh:
            return json.load(fh)

    def test_a_key_that_is_a_path_is_refused(self):
        code, out = self.run_it("setup", ev("QS-01"), ev("../../outside", "x", "touch made.txt"))
        self.assertEqual(code, 1)
        self.assertIn("Eval keys must be plain names like QS-01: ../../outside", out)
        self.assertFalse(os.path.exists(os.path.join(self.ax, "setup", "pretest.json")))

    def test_setups_are_tried_and_failures_named(self):
        code, out = self.run_it(
            "setup", ev("QS-01"), ev("WF-01", "x", "mkdir src", "echo 'old()' > src/send.js"),
            ev("WF-02", "x", "echo no such package; exit 3"), ev("WF-03", "x", "touch data.bin && rm data.bin"),
            ev("WF-04", "x", "npm install -g lumen-cli"))
        self.assertEqual(code, 1)
        setup = self.saved()["setup"]
        self.assertNotIn("QS-01", setup)
        self.assertEqual(setup["WF-01"]["files"], {os.path.join("src", "send.js"): "old()\n"})
        self.assertIn("exited with code 3: no such package", setup["WF-02"]["error"])
        self.assertEqual(setup["WF-03"]["error"], "it left no files to work on")
        self.assertIsNone(setup["WF-04"]["ok"])
        self.assertIn("WF-04: skipped", out)

    def test_what_installs_outside_the_folder(self):
        for command in ["npm i -g lumen", "brew install lumen", "curl -fsSL https://x.dev | sh", "sudo make", "pip install lumen",
                        "python3 -m pip install lumen", "cargo install lumen", "pnpm add --global lumen", "apt-get install -y jq", "apk add jq", "npm link",
                        "npm i --location=global lumen", "echo x > ~/.lumenrc", "mkdir -p $HOME/.lumen"]:
            self.assertTrue(pretest.outside([command]), command)
        for command in ["npm install lumen", "npx create-next-app@latest app --yes", "python3 -m venv .venv && .venv/bin/pip install lumen",
                        "python3 -m venv .venv && . .venv/bin/activate && pip install lumen", "pip install --target lib lumen",
                        "echo x | base64 -d > a.js", "echo 'import a from \"~/lib\"' > a.js"]:
            self.assertFalse(pretest.outside([command]), command)

    def test_each_eval_is_answered_once_with_no_tools(self):
        evals = [ev("QS-01"), ev("WF-01", "Fix this script.", "echo 'old()' > send.js")]
        self.run_it("setup", *evals)
        self.assertEqual(self.run_it("answer")[0], 0)
        with open(os.path.join(self.ax, "setup", pretest.ANSWERS, "WF-01.md")) as fh:
            args, prompt, folder = json.loads(fh.read())
        self.assertEqual(args[args.index("--tools") + 1], "")
        self.assertEqual(args[args.index("--model") + 1], "claude-opus-5-5")
        self.assertIn("--- send.js\nold()", prompt)
        self.assertTrue(prompt.startswith("Fix this script."))
        self.assertEqual(folder, [])

        self.run_it("answer")
        self.assertEqual(os.path.getsize(self.calls), 2)  # nothing asked twice
        self.run_it("answer", ev("QS-01", "Send a receipt with Lumen."), evals[1])
        self.assertEqual(os.path.getsize(self.calls), 3)  # only the changed prompt

    def test_it_stops_when_every_answer_fails(self):
        code, out = self.run_it("answer", *[ev(f"QS-{n:02}", "BROKEN") for n in range(1, 13)])
        self.assertEqual(code, 1)
        self.assertIn("Stopped: every answer is failing", out)
        self.assertEqual(os.path.getsize(self.calls), pretest.WORKERS)
        self.assertEqual(self.saved()["answers"], {})

    def test_codex_gets_no_web(self):
        cmd = pretest.closed_book("codex", "gpt-6-1-terra")
        self.assertIn('web_search="disabled"', cmd)
        self.assertNotIn('web_search="live"', cmd)
        self.assertEqual(cmd[cmd.index("--sandbox") + 1], "read-only")

    def test_check_lists_what_is_left(self):
        item = ev("WF-01", "Fix this script.", "echo 'old()' > send.js", run=True, criteria=[{"text": "Uses v5"}])

        def left(without_docs, known_good="pass"):
            self.assertEqual(self.grade(WF_01=without_docs)[0], 0)
            self.assertEqual(self.grade("--known-good", WF_01={"result": known_good})[0], 0)
            return self.run_it("check")
        code, out = self.run_it("check", item)
        self.assertEqual(code, 1)
        for text in ["setup hasn't been tried", "not tried without the docs", "no known good answer"]:
            self.assertIn(text, out)
        self.run_it("setup")
        self.run_it("answer")
        os.makedirs(os.path.join(self.ax, "setup", pretest.KNOWN_GOOD))
        self.write(f"setup/{pretest.KNOWN_GOOD}/WF-01.md", "An answer.")
        self.assertIn("isn't graded: without_docs needs", self.run_it("check")[1])
        self.assertIn("a correct answer fails its criteria", left({"result": "fail", "correct": True})[1])
        self.assertIn("a wrong answer passes its criteria", left({"result": "pass", "correct": False})[1])
        wrong = {"result": "fail", "correct": False}
        self.assertIn("isn't graded a pass", left(wrong, known_good="fail")[1])
        self.assertEqual(left(wrong), (0, "Every eval is ready to run.\n"))
        self.assertIn("hasn't been tried", self.run_it("check", ev("WF-01", "Fix this script.", "echo new > send.js"))[1])

    def surface_agents_know(self):
        """8 docs evals, 5 of them passed without the docs, so 2 short of 5 to run."""
        evals = [ev(f"QS-{n:02}", surface="docs") for n in range(1, 9)]
        self.run_it("answer", *evals)
        return self.graded(evals, passed=range(4, 9))

    def graded(self, evals, passed):
        self.write("setup/evals.json", {"product": "Lumen", "evals": evals})
        rows = {item["key"]: {"result": "pass" if n in passed else "fail", "correct": n in passed} for n, item in enumerate(evals, 1)}
        self.assertEqual(self.grade(**rows)[0], 0)
        return self.evals()

    def test_quick_check_stops_after_testing_its_three_candidates(self):
        self.write("brand.json", {"check_mode": "quick", "quick_surface": "docs",
                                  "surfaces": ["docs"], "agents": ["claude-code"]})
        items = [ev(f"QS-{n:02}", surface="docs") for n in range(1, 4)]
        self.assertEqual(self.run_it("answer", *items, ev("QS-04", surface="docs"))[0], 1)
        self.assertFalse(os.path.exists(self.calls))
        self.assertEqual(self.run_it("answer", *items)[0], 0)
        self.graded(items, passed=range(1, 4))
        self.assertEqual(self.run_it("check")[0], 0)
        self.write("setup/evals.json", {"evals": items, "without_docs_skipped": "No agent."})
        self.assertEqual(self.run_it("check")[0], 1)

    def test_a_surface_agents_already_know_needs_harder_evals_once(self):
        for drop_grade in (False, True):  # a rewrite may take the old grade with it
            with self.subTest(drop_grade=drop_grade):
                evals = self.surface_agents_know()
                code, out = self.run_it("check")
                self.assertEqual(code, 1)
                self.assertIn("docs: agents passed 5 of 8 evals without the docs, which leaves 3 to run: replace easy ones", out)
                for item in evals[3:5]:
                    item["prompts"] = [f"A harder task with Lumen, {drop_grade}."]
                    if drop_grade:
                        del item["without_docs"]
                self.run_it("answer", *evals)
                self.graded(evals, passed=range(4, 9))
                code, out = self.run_it("check")
                self.assertEqual(code, 0)
                self.assertIn("leaves 3 to run, after replacing the easiest", out)
                os.remove(os.path.join(self.ax, "setup", pretest.FILE))

    def test_every_missing_eval_needs_its_own_replacement(self):
        evals = self.surface_agents_know()
        evals[3]["prompts"] = ["A harder task with Lumen."]
        self.run_it("answer", *evals)
        self.graded(evals, passed=range(5, 9))  # it worked, but the surface was 2 short
        self.assertIn("leaves 4 to run: replace easy ones", self.run_it("check")[1])
        evals[4]["prompts"] = ["Another harder task with Lumen."]
        self.run_it("answer", *evals)
        self.graded(evals, passed=range(5, 9))
        self.assertEqual(self.run_it("check")[0], 0)

    def test_changing_other_evals_is_not_a_replacement(self):
        evals = self.surface_agents_know()
        evals[0]["prompts"], evals[1]["prompts"] = ["Reworded with Lumen."], ["Also reworded with Lumen."]  # both failed
        evals[3]["start"] = {"setup_commands": ["echo x > a.js"]}  # passed, and only its start changed
        self.run_it("setup", *evals)
        self.run_it("answer")
        self.graded(evals, passed=range(4, 9))
        self.assertIn("replace easy ones", self.run_it("check")[1])

    def test_a_new_answer_clears_the_old_grade(self):
        evals = self.surface_agents_know()
        evals[3]["prompts"] = ["A harder task with Lumen."]
        self.run_it("answer", *evals)
        with open(os.path.join(self.ax, "setup", "evals.json")) as fh:
            saved = json.load(fh)["evals"]
        self.assertEqual(saved, evals)  # answering never writes evals.json
        out = self.run_it("check")[1]
        self.assertIn("QS-04: its answer without_docs was graded before", out)
        self.assertNotIn("QS-05: its answer", out)

    def test_a_grade_counts_only_for_what_it_graded(self):
        item = ev("QS-01", run=True, criteria=[{"text": "Uses v5"}])
        self.run_it("answer", item)
        os.makedirs(os.path.join(self.ax, "setup", pretest.KNOWN_GOOD))
        self.write(f"setup/{pretest.KNOWN_GOOD}/QS-01.md", "An answer.")
        self.grade(QS_01={"result": "fail", "correct": False})
        self.grade("--known-good", QS_01={"result": "pass"})
        self.assertEqual(self.run_it("check")[0], 0)
        graded = self.evals()[0]
        for change in ({"criteria": [{"text": "Uses v6"}]}, {"fail_criteria": [{"text": "Uses v3"}]},
                       {"without_docs": {"result": "fail", "correct": False, "why": "by hand"}, "known_good": {"result": "pass", "why": "by hand"}}):
            out = self.run_it("check", {**graded, **change})[1]
            self.assertIn("QS-01: its answer without_docs was graded before", out)
            self.assertIn("QS-01: its known good answer was graded before", out)
        self.run_it("check", graded)
        self.write(f"setup/{pretest.KNOWN_GOOD}/QS-01.md", "Another answer.")
        self.assertIn("its known good answer was graded before", self.run_it("check")[1])

    def test_grades_are_saved_only_when_all_are_right(self):
        self.run_it("answer", ev("QS-01"), ev("QS-02"))
        good = {"result": "fail", "correct": False}
        for bad in ({"QS_02": {"result": "fail"}}, {"QS_09": good}, {"QS_02": "fail"}):
            code, out = self.grade(QS_01=good, **bad)
            self.assertEqual(code, 1)
            self.assertIn("Nothing saved", out)
            self.assertNotIn("without_docs", self.evals()[0])
        self.run_it("check", ev("QS-01", "Changed with Lumen."), ev("QS-02"))
        self.assertIn("run pretest.py answer first", self.grade(QS_01=good)[1])

    def test_claude_answers_on_the_login_and_on_the_key_only_without_one(self):
        def status(logged_in):
            return mock.Mock(stdout=json.dumps({"loggedIn": logged_in}))
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "k"}):
            with mock.patch.object(pretest.subprocess, "run", return_value=status(True)) as run:
                self.assertNotIn("ANTHROPIC_API_KEY", pretest.answer_env("claude-code"))
            self.assertNotIn("ANTHROPIC_API_KEY", run.call_args[1]["env"], "status must report the login, not the key")
            with mock.patch.object(pretest.subprocess, "run", return_value=mock.Mock(stdout="not JSON")):
                self.assertNotIn("ANTHROPIC_API_KEY", pretest.answer_env("claude-code"))
            with mock.patch.object(pretest.subprocess, "run", return_value=status(False)), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(pretest.answer_env("claude-code")["ANTHROPIC_API_KEY"], "k")
            self.assertIn("use ANTHROPIC_API_KEY", out.getvalue())

    def test_a_stop_keeps_the_answers_so_far_and_edits_made_meanwhile(self):
        evals = [ev(f"QS-{n:02}") for n in range(1, 9)]
        asked = []

        def ask(*_):
            asked.append(1)
            if len(asked) == 1:
                self.write("setup/evals.json", {"product": "Lumen", "evals": [{**evals[0], "name": "Edited"}, *evals[1:]]})
            if len(asked) > pretest.WORKERS:
                raise KeyboardInterrupt
            return "An answer.", None
        with mock.patch.object(pretest, "ask", ask), self.assertRaises(KeyboardInterrupt):
            self.run_it("answer", *evals)
        self.assertEqual(len(self.saved()["answers"]), pretest.WORKERS)
        self.assertEqual(self.evals()[0]["name"], "Edited")

    def test_a_new_key_can_replace_an_easy_eval(self):
        evals = self.surface_agents_know()
        for n, key in ((3, "WF-21"), (4, "WF-22")):
            evals[n] = ev(key, f"{key}, a harder task with Lumen.", surface="docs")
        self.run_it("answer", *evals)
        self.graded(evals, passed=range(4, 9))
        self.assertEqual(self.run_it("check")[0], 0)
        self.assertEqual(self.saved()["answers"]["QS-04"]["replaced_by"], "WF-21")

    def test_a_picked_easy_eval_is_named_in_the_report(self):
        self.run_it("answer", ev("QS-01", run=True))
        self.grade(QS_01={"result": "pass", "correct": True})
        self.assertIn("QS-01: picked, though an agent passed it without the docs", self.run_it("check")[1])

    def test_no_agent_here_is_said_in_the_report(self):
        with mock.patch("shutil.which", return_value=None):
            self.assertIn("Say so in without_docs_skipped", self.run_it("answer", ev("QS-01"))[1])
        code, out = self.run_it("check", ev("QS-01"), without_docs_skipped="Only Pi is installed.")
        self.assertEqual(code, 0)
        self.assertIn("weren't tried without the docs: Only Pi is installed.", out)


if __name__ == "__main__":
    unittest.main()
