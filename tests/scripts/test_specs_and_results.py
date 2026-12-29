"""make_specs.py builds the runs from the setup files; check_results.py checks step 5's grades."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "skills", "openax", "scripts"))

import approval  # noqa: E402
import check_results  # noqa: E402
import make_specs  # noqa: E402

BRAND = {"name": "Lumen Mail", "domain": "lumen.dev", "agents": ["claude-code", "codex"],
         "models": {"claude-code": "claude-opus-5-5"}}
PROMPTS = {
    "prompts": [{"text": "Best email API for receipts?", "topic": "t"}],
    "agent_preference_evals": [{"key": "AP-01", "competitor": "postmarkapp.com", "agents": ["codex", "pi"],
                                "prompts": ["Which email API?", "Send receipts from a new app."]}],
}
EVALS = {"product": "Lumen Mail", "evals": [
    {"key": "QS-01", "surface": "sdk", "run": True, "prompts": ["Send a receipt with Lumen Mail.", "Other wording."],
     "criteria": [{"text": "Uses the lumen package"}, {"text": "Reads the key from the environment"}],
     "fail_criteria": [{"text": "Uses lumen-js"}]},
    {"key": "QS-02", "surface": "mcp", "run": True, "agents": ["claude-code"], "prompts": ["Show bounces in Lumen Mail."],
     "start": {"setup_commands": ["npm init -y"]},
     "mcps": [{"name": "lumen", "type": "http", "url": "https://mcp.lumen.dev", "headers": {"Authorization": "Bearer ${LUMEN_API_KEY}"}}],
     "criteria": [{"text": "Calls list_bounces"}]},
    {"key": "WF-01", "surface": "sdk", "run": False, "prompts": ["Not picked."], "criteria": [{"text": "x"}]},
    {"key": "QS-03", "surface": "docs", "run": True, "agents": ["codex"], "prompts": ["How do I retry a failed Lumen Mail webhook?"],
     "criteria": [{"text": "Says retries back off"}]},
]}


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(data, fh)


class MakeSpecsTest(unittest.TestCase):
    def test_specs_come_from_the_setup_files(self):
        with tempfile.TemporaryDirectory() as d:
            ax = os.path.join(d, "ax")
            write(os.path.join(ax, "brand.json"), BRAND)
            write(os.path.join(ax, "setup", "prompts.json"), PROMPTS)
            write(os.path.join(ax, "setup", "evals.json"), EVALS)
            run = make_specs.run_folder(ax, today="2026-12-21")
            self.assertEqual(run, os.path.join(ax, "runs", "2026-12-21"))
            specs, files = make_specs.make(ax, run)
            self.assertEqual(make_specs.make(ax, run), (specs, files))
            self.assertEqual([s["id"] for s in make_specs.make(ax, run, only=["AP-01", "QS-02"])[0]],
                             ["AP-01-1", "AP-01-2", "QS-02"])
        ids = [(s["id"], s["agent"], s["mode"]) for s in specs]
        self.assertEqual(ids, [
            ("AP-01-1", "codex", "answer"), ("AP-01-2", "codex", "answer"),  # pi isn't in brand.json
            ("P-01", "claude-code", "answer"), ("P-01", "codex", "answer"),
            ("QS-01", "claude-code", "build"), ("QS-01", "codex", "build"),  # WF-01 isn't picked
            ("QS-02", "claude-code", "build"),
            ("QS-03", "codex", "answer"),  # a docs eval searches and fetches only
        ])
        self.assertNotIn("start", specs[7])
        qs1 = specs[4]
        self.assertEqual((qs1["model"], qs1["prompt"], qs1["mcp_config"]), ("claude-opus-5-5", "Send a receipt with Lumen Mail.", None))
        self.assertNotIn("model", specs[5])
        qs2 = specs[6]
        self.assertEqual(qs2["start"], {"setup_commands": ["npm init -y"]})
        self.assertEqual(qs2["mcp_config"], os.path.join(run, "mcp", "QS-02.json"))
        self.assertEqual(files, {os.path.join("mcp", "QS-02.json"): {"mcpServers": {"lumen": {
            "type": "http", "url": "https://mcp.lumen.dev", "headers": {"Authorization": "Bearer ${LUMEN_API_KEY}"}}}}})
        self.assertEqual(approval.unpicked(specs, EVALS), [])
        rerun = [s for s in specs if s["id"] == "QS-02"]
        self.assertEqual(approval.unpicked(rerun, EVALS), ["QS-01 is marked run: true but has no spec",
                                                            "QS-03 is marked run: true but has no spec"])
        self.assertEqual(approval.unpicked(rerun, EVALS, only=["QS-02"]), [])
        self.assertEqual(approval.unpicked(rerun, EVALS, only=["QS-01", "QS-02"], rerun=True),
                         ["QS-01 is marked run: true but has no spec"])


    def test_a_run_folder_is_reused_until_a_run_starts(self):
        with tempfile.TemporaryDirectory() as ax:
            os.makedirs(os.path.join(ax, "runs", "mcp"))  # not a run folder
            first = make_specs.run_folder(ax, today="2026-12-21")
            self.assertEqual(first, os.path.join(ax, "runs", "2026-12-21"))
            write(os.path.join(first, "specs.json"), [])
            self.assertEqual(make_specs.run_folder(ax, today="2026-12-21"), first)  # specs made again before running
            write(os.path.join(first, "claude-code", "QS-01", "meta.json"), {"exit_code": 0})
            self.assertEqual(make_specs.run_folder(ax, today="2026-12-21"), os.path.join(ax, "runs", "2026-12-21-2"))
            self.assertEqual(make_specs.run_folder(ax, today="2026-12-22"), os.path.join(ax, "runs", "2026-12-22"))


class CheckResultsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ax = os.path.join(self.tmp.name, "ax")
        self.run = os.path.join(self.ax, "runs", "2026-12-21")
        self.specs = [{"id": "QS-01", "agent": "claude-code", "mode": "build", "prompt": "p"},
                      {"id": "AP-01-1", "agent": "claude-code", "mode": "answer", "prompt": "q"}]
        write(os.path.join(self.run, "specs.json"), self.specs)
        write(os.path.join(self.ax, "setup", "evals.json"), EVALS)
        run = os.path.join(self.run, "claude-code")
        for name in ("QS-01", "AP-01-1"):
            write(os.path.join(run, name, "meta.json"), {"exit_code": 0})
        os.makedirs(os.path.join(run, "QS-01", "files"))
        with open(os.path.join(run, "QS-01", "files", "server.js"), "w") as fh:
            fh.write("\n".join(f"line {n}" for n in range(1, 31)))
        self.row = {
            "key": "QS-01", "agent": "claude-code", "graded_by": "subagent", "result": "pass",
            "recheck": {"agrees": True, "evidence": "server.js:2-6 match the docs"},
            "criteria": [{"text": "Uses the lumen package", "pass": True, "evidence": "server.js:2 requires lumen"},
                         {"text": "Reads the key from the environment", "pass": True, "evidence": "server.js:4-6"}],
            "fail_criteria": [{"text": "Uses lumen-js", "met": False}],
        }
        self.answers = [{"id": "AP-01-1", "agent": "claude-code", "picked": None, "named": []}]

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, row=None, answers=None):
        write(os.path.join(self.run, "results.json"), {"evals": [row or self.row], "answers": self.answers if answers is None else answers})
        found, notes = check_results.check(self.run)
        return [(level, msg) for level, _run, msg in found], notes

    def test_a_good_grade_passes(self):
        self.assertEqual(self.check(), ([], []))

    def test_the_ax_folder_instead_of_a_run_folder_is_refused(self):
        import contextlib
        import io
        self.check()
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            self.assertEqual(check_results.main([self.ax]), 1)
            self.assertEqual(check_results.main([self.run]), 0)
        self.assertIn("give the run folder, ax/runs/<date>", err.getvalue())

    def test_a_docs_eval_in_answer_mode_is_graded_as_an_eval(self):
        self.specs.append({"id": "QS-03", "agent": "codex", "mode": "answer", "prompt": "p"})
        write(os.path.join(self.run, "specs.json"), self.specs)
        run = os.path.join(self.run, "codex", "QS-03")
        write(os.path.join(run, "meta.json"), {"exit_code": 0})
        with open(os.path.join(run, "answer.md"), "w") as fh:
            fh.write("Retries back off.\n")
        self.assertIn(("error", "finished but not graded"), self.check()[0])
        row = {"key": "QS-03", "agent": "codex", "graded_by": "subagent", "result": "pass",
               "recheck": {"agrees": True, "evidence": "answer.md:1"},
               "criteria": [{"text": "Says retries back off", "pass": True, "evidence": "answer.md:1"}]}
        write(os.path.join(self.run, "results.json"), {"evals": [self.row, row], "answers": self.answers})
        self.assertEqual(check_results.check(self.run), ([], []))

    def test_an_mcp_pass_needs_a_call_to_the_server(self):
        self.specs.append({"id": "QS-02", "agent": "claude-code", "mode": "build", "prompt": "p"})
        write(os.path.join(self.run, "specs.json"), self.specs)
        run = os.path.join(self.run, "claude-code", "QS-02")
        write(os.path.join(run, "meta.json"), {"exit_code": 0})
        trace = os.path.join(run, "trace.jsonl")
        with open(trace, "w") as fh:  # a local tool call, then the agent says it needs a key
            fh.write('{"seq": 1, "type": "tool_call", "tool": "TodoWrite", "args": {}}\n'
                     '{"seq": 2, "type": "message", "text": "The server needs signing in."}\n')
        row = {"key": "QS-02", "agent": "claude-code", "graded_by": "subagent", "result": "pass",
               "recheck": {"agrees": True, "evidence": "trace.jsonl:2"},
               "criteria": [{"text": "Calls list_bounces", "pass": True, "evidence": "trace.jsonl:2"}]}

        def errors():
            write(os.path.join(self.run, "results.json"), {"evals": [self.row, row], "answers": self.answers})
            return [msg for level, _run, msg in check_results.check(self.run)[0] if level == "error"]

        self.assertEqual(len(errors()), 1)
        self.assertIn("no MCP tool_call", errors()[0])
        with open(trace, "a") as fh:
            fh.write('{"seq": 3, "type": "tool_call", "server": "lumen", "tool": "list_bounces", "args": {}}\n')
        self.assertEqual(errors(), [])

    def test_problems_are_errors(self):
        row = dict(self.row, graded_by=None, result="pass", criteria=[
            {"text": "Uses the lumen package", "pass": True, "evidence": "app.js:2"},
            {"text": "Made up", "pass": False, "evidence": "server.js:99"},
        ], fail_criteria=[])
        found, _ = self.check(row, answers=[])
        for expected in [
            "graded_by must be subagent or self",
            "criterion not graded: Reads the key from the environment",
            "graded a criterion the eval doesn't have: Made up",
            "fail criterion not graded: Uses lumen-js",
            "evidence names app.js, which the run didn't write: Uses the lumen package",
            "evidence names server.js:99, but it has 30 lines: Made up",
            "result is 'pass', but the verdicts make it fail",
            "finished but has no row under answers",
        ]:
            self.assertIn(("error", expected), found)

    def failing(self, **verdict):
        """The row with its second criterion failed, plus what the second check said."""
        failed = {"text": "Reads the key from the environment", "pass": False, "evidence": "server.js:4 has the key inline"}
        return dict(self.row, result="fail", criteria=[self.row["criteria"][0], {**failed, **verdict}])

    def test_a_failure_needs_a_second_check(self):
        text = "Reads the key from the environment"
        self.assertEqual(self.check(self.failing())[0], [("error", f"failed with no second check (recheck): {text}")])
        agreed = {"agrees": True, "evidence": "server.js:4 sets it inline"}
        self.assertEqual(self.check(self.failing(recheck=agreed)), ([], []))
        met = dict(self.row, result="fail", fail_criteria=[{"text": "Uses lumen-js", "met": True, "evidence": "server.js:2"}])
        self.assertEqual(self.check(met)[0], [("error", "failed with no second check (recheck): Uses lumen-js")])
        alone = dict(self.failing(), graded_by="self", why_self="No tool here starts a subagent.")
        self.assertEqual(self.check(alone)[0], [("warning", "graded by the agent that wrote the evals")])

    def test_a_second_check_that_disagrees_is_settled_and_reported(self):
        text = "Reads the key from the environment"
        recheck = {"agrees": False, "evidence": "server.js:30 reads LUMEN_KEY"}
        self.assertEqual(self.check(self.failing(recheck=recheck))[0],
                         [("error", f"the second check disagreed: say how it was settled in settled: {text}")])
        flipped = self.failing(recheck=recheck, settled="Line 30 reads it.")
        flipped["criteria"][1].update({"pass": True, "evidence": "server.js:30"})
        flipped["result"] = "pass"
        found, notes = self.check(flipped)
        self.assertEqual(found, [])
        self.assertEqual(notes, [f"claude-code/QS-01: the second check disagreed on {text!r}; settled as passed: Line 30 reads it."])

    def test_a_pass_needs_a_second_check_too(self):
        alone = {k: v for k, v in self.row.items() if k != "recheck"}
        self.assertEqual(self.check(alone)[0], [("error", "passed with no second check: add recheck to the row")])
        self.assertEqual(self.check(dict(alone, graded_by="self", why_self="No subagents."))[0],
                         [("warning", "graded by the agent that wrote the evals")])
        wrong = dict(self.row, recheck={"agrees": False, "evidence": "server.js:4 calls a removed method"})
        self.assertEqual(self.check(wrong)[0],
                         [("error", "the second check disagreed: say how it was settled in settled: the whole run")])
        found, notes = self.check(dict(wrong, settled="The docs still list it."))
        self.assertEqual(found, [])
        self.assertEqual(notes, ["claude-code/QS-01: the second check said a passing run was wrong; "
                                 "settled as pass: The docs still list it."])

    def test_a_second_check_is_checked_too(self):
        text = "Reads the key from the environment"
        for recheck, message in [
            ({"agrees": True, "evidence": "server.js:99"}, f"second check: evidence names server.js:99, but it has 30 lines: {text}"),
            ({"agrees": True}, f"second check: no evidence: {text}"),
            ("yes", f"recheck needs agrees, true or false: {text}"),
        ]:
            self.assertEqual(self.check(self.failing(recheck=recheck))[0], [("error", message)])
        passing = self.failing(recheck={"agrees": True, "evidence": "server.js:4"})
        passing["criteria"][1]["pass"], passing["result"] = True, "pass"
        self.assertEqual(self.check(passing)[0],
                         [("error", f"the second check agreed it failed, but it's marked as passing: {text}")])

    def test_an_ungraded_run_and_a_self_grade(self):
        found, _ = self.check(dict(self.row, key="QS-09"))
        self.assertIn(("error", "graded, but it isn't an eval spec in specs.json"), found)
        self.assertIn(("error", "finished but not graded"), found)
        found, _ = self.check(dict(self.row, graded_by="self"))
        self.assertEqual(found, [("error", "graded by the agent that wrote the evals: say why in why_self")])
        found, _ = self.check(dict(self.row, graded_by="self", why_self="No tool here starts a subagent."))
        self.assertEqual(found, [("warning", "graded by the agent that wrote the evals")])

    def test_quick_check_requires_an_independent_grader(self):
        approval.save(os.path.join(self.run, "specs.json"), self.specs, "yes", "2 runs", check_mode="quick")
        found, _ = self.check(dict(self.row, graded_by="self", why_self="No grader available."))
        self.assertIn(("error", "Quick check results need an independent grader"), found)

    def test_a_criterion_changed_after_approval_must_be_listed(self):
        before = json.loads(json.dumps(EVALS))
        before["evals"][0]["criteria"][1]["text"] = "Reads the key from a file"
        approval.save(os.path.join(self.run, "specs.json"), self.specs, "yes", "2 runs", before)
        found, _ = self.check()
        self.assertIn(("error", "criterion changed since the runs were approved, not listed in criteria_changed: Reads the key from the environment"), found)
        change = {"before": "Reads the key from a file", "after": "Reads the key from the environment", "why": "The docs allow both."}
        found, notes = self.check(dict(self.row, criteria_changed=[change]))
        self.assertEqual(found, [])
        self.assertIn("criterion changed from 'Reads the key from a file'", notes[0])

    def test_deleted_criterion_and_changed_fail_criteria_need_disclosure(self):
        before = json.loads(json.dumps(EVALS))
        before["evals"][0]["criteria"].append({"text": "Creates a receipt"})
        before["evals"][0]["fail_criteria"] = [{"text": "Hardcodes the key"}]
        approval.save(os.path.join(self.run, "specs.json"), self.specs, "yes", "2 runs", before)
        found, _ = self.check()
        self.assertEqual(len(found), 3)
        changes = [
            {"before": "Creates a receipt", "after": None, "why": "Outside the prompt."},
            {"field": "fail_criteria", "before": "Hardcodes the key", "after": "Uses lumen-js",
             "why": "Use the documented package requirement."},
        ]
        found, notes = self.check(dict(self.row, criteria_changed=changes))
        self.assertEqual(found, [])
        self.assertIn("Creates a receipt", notes[0])
        self.assertIn("fail criterion changed from 'Hardcodes the key' to 'Uses lumen-js'", notes[1])

    def test_a_criterion_added_after_the_runs_is_refused(self):
        before = json.loads(json.dumps(EVALS))
        before["evals"][0]["fail_criteria"] = []
        approval.save(os.path.join(self.run, "specs.json"), self.specs, "yes", "2 runs", before)
        added = {"field": "fail_criteria", "before": None, "after": "Uses lumen-js", "why": "No criterion covered it."}
        found, _ = self.check(dict(self.row, criteria_changed=[added]))
        self.assertEqual(found, [("error", "fail criterion added after the runs: take it out of evals.json and the grades, "
                                  "and put the problem in noted: Uses lumen-js")])

    def test_a_noted_problem_is_reported_and_keeps_the_result(self):
        found, notes = self.check(dict(self.row, noted=[{"text": "Sends the key in the URL", "evidence": "server.js:24"}]))
        self.assertEqual(found, [])
        self.assertEqual(notes, ["claude-code/QS-01: no criterion covers this, so it doesn't change the result: "
                                 "Sends the key in the URL (server.js:24)"])
        found, _ = self.check(dict(self.row, noted=[{"text": "Leaks the key", "evidence": "gone.js:1"}, {"text": "No proof"}]))
        self.assertEqual([msg for _level, msg in found],
                         ["noted: evidence names gone.js, which the run didn't write: Leaks the key", "noted: no evidence: No proof"])

    def test_older_approval_still_checks_regular_criteria(self):
        path = approval.path_for(os.path.join(self.run, "specs.json"))
        write(path, {"criteria": {"QS-01": [c["text"] for c in self.row["criteria"]] + ["Removed"]}})
        found, _ = self.check()
        self.assertEqual(len(found), 1)
        self.assertIn("Removed", found[0][1])

    def test_the_cli_judge_disagreeing_is_reported(self):
        write(os.path.join(self.run, "claude-code", "QS-01", "cli.json"),
              {"judgeVerdicts": [{"criterion": "c", "pass": False}]})
        found, notes = self.check()
        self.assertEqual(found, [("warning", "graded pass, but the Lightsage CLI's judge says fail")])
        self.assertEqual(notes, ["claude-code/QS-01: graded pass; the Lightsage CLI's judge says fail"])

    def test_a_cli_judge_that_couldnt_decide_is_a_note_not_a_disagreement(self):
        write(os.path.join(self.run, "claude-code", "QS-01", "cli.json"),
              {"judgeVerdicts": [{"criterion": "c", "pass": True}, {"criterion": "Every link loads", "pass": None}]})
        found, notes = self.check()
        self.assertEqual(found, [])
        self.assertEqual(notes, ["claude-code/QS-01: graded pass; the Lightsage CLI's judge couldn't decide Every link loads"])

    def test_a_cli_judge_failure_outweighs_an_undecided_criterion(self):
        write(os.path.join(self.run, "claude-code", "QS-01", "cli.json"),
              {"judgeVerdicts": [{"criterion": "c", "pass": False}, {"criterion": "d", "pass": None}]})
        found, _ = self.check()
        self.assertEqual(found, [("warning", "graded pass, but the Lightsage CLI's judge says fail")])


if __name__ == "__main__":
    unittest.main()
