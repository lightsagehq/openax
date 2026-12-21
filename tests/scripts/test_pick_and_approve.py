"""The step 3 rules: a surface's eval set, picking which to run, and the user's approval."""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "skills", "openax", "scripts"))

import approval  # noqa: E402
import bundle  # noqa: E402
import check_evals  # noqa: E402
import cli_runs  # noqa: E402
import estimate_runs  # noqa: E402
import make_specs  # noqa: E402
import pick_evals  # noqa: E402
import pretest  # noqa: E402
import run_agent  # noqa: E402

OPS = ["send", "verify", "templates", "domains", "batch", "events"]
ANGLES = ["framework", "errors", "bulk", "auth", "events", "migration", "edge-case"]


def ev(key, covers, reach=2, risk=2, **extra):
    item = {"key": key, "name": key, "surface": "sdk", "covers": covers, "reach": reach, "risk": risk, "unfair_criteria": [],
            "prompts": [f"{key} with Lumen Mail."], "agents": ["claude-code"],
            "origin": {"kind": "docs", "url": "https://docs.lumen.dev/sdk"},
            "criteria": [{"text": "Uses the SDK", "source": "https://docs.lumen.dev/sdk"}]}
    if key.startswith("WF"):
        item["angle"] = ANGLES[int(key[3:]) % len(ANGLES)]
    item.update(extra)
    return item


ISSUE = {"kind": "issue", "url": "https://github.com/lumen/lumen-js/issues/12"}
CHANGE = {"kind": "change", "url": "https://docs.lumen.dev/changelog"}
SEARCHED = {"searches": {"sdk": {"github": {"status": "ok", "found": 3}, "stackoverflow": {"status": "ok", "found": 0},
                                 "exa": {"status": "failed", "why": "refused"}}},
            "threads": [{"url": f"https://github.com/lumen/lumen-js/issues/{n}", "surfaces": ["sdk"]} for n in range(3)]}
PROJECT = {"setup_commands": ["npm init -y && npm install lumen@3", "echo 'old()' > send.js"]}


def surface():
    """10 evals on one surface that pass every rule."""
    return {
        "product": "Lumen Mail",
        "criteria_by": "subagent",
        "operations": {"sdk": [{"name": op, "source": "https://docs.lumen.dev/sdk"} for op in OPS]},
        "evals": [
            ev("QS-01", ["send"], reach=3, risk=1),
            ev("QS-02", ["verify"], reach=2, risk=1),
            ev("QS-03", ["templates"], reach=1, risk=1),
            ev("WF-01", ["send", "events"], reach=3, risk=3, origin=ISSUE),
            ev("WF-02", ["send", "batch"], reach=3, risk=2, origin=ISSUE),
            ev("WF-03", ["domains", "send"], reach=2, risk=2),
            ev("WF-04", ["templates", "send"], reach=2, risk=2, drift=True, origin=CHANGE, start=PROJECT),
            ev("WF-05", ["send", "events"], reach=3, risk=3, angle="errors"),
            ev("WF-06", ["verify", "events"], reach=1, risk=2, start=PROJECT),
            ev("WF-07", ["batch", "domains"], reach=1, risk=1),
        ],
    }


def errors(found):
    return [(key, msg) for level, key, msg in found if level == "error"]


def warnings(found):
    return [(key, msg) for level, key, msg in found if level == "warning"]


class PlanTest(unittest.TestCase):
    def test_a_good_surface_has_no_errors(self):
        data = surface()
        self.assertEqual(errors(check_evals.check(data, offline=True) + check_evals.plan(data)), [])

    def test_each_rule_is_an_error(self):
        data = surface()
        evals = {e["key"]: e for e in data["evals"]}
        evals["QS-01"]["covers"] = ["sendd"]
        evals["QS-02"]["start"] = {"repository": "https://github.com/x/y"}
        evals["WF-01"]["covers"] = ["events"]
        evals["WF-01"]["angle"] = "framework"
        evals["WF-06"]["covers"] = []
        evals["WF-02"]["angle"] = "speed"
        evals["WF-03"]["reach"] = 5
        evals["WF-04"]["drift"] = False
        evals["WF-05"]["prompts"] = ["Call POST /emails with Lumen Mail."]
        found = errors(check_evals.check(data, offline=True) + check_evals.plan(data))
        for expected in [
            ("QS-01", "covers 'sendd', which isn't in operations.sdk"),
            ("QS-02", "start takes only setup_commands, not repository"),
            ("WF-01", "a workflow on one operation needs the angle bulk, edge-case, errors, migration; otherwise cover 2 or more"),
            ("WF-06", "covers no operation"),
            ("WF-02", "angle must be one of auth, bulk, edge-case, errors, events, framework, migration"),
            ("WF-03", "reach must be 1, 2 or 3"),
            ("sdk", "no drift eval: mark one on something renamed, deprecated or new in the last year with drift: true"),
            ("WF-05", "prompt names an endpoint"),
        ]:
            self.assertIn(expected, found)

    def test_coverage_errors_for_the_first_8_and_warns_after(self):
        data = surface()
        data["operations"]["sdk"] += [{"name": f"op{n}"} for n in range(4)]
        found = check_evals.plan(data)
        self.assertIn(("sdk", "no eval covers op0, op1"), errors(found))
        self.assertIn(("sdk", "no eval covers op2, op3"), warnings(found))

    def test_a_surface_without_operations_is_an_error(self):
        data = surface()
        del data["operations"]
        self.assertIn(("sdk", "no operations listed: add operations.sdk, most used first"), errors(check_evals.plan(data)))

    def test_docs_and_skills_surfaces_can_pass_every_rule(self):
        docs, skills = surface(), surface()
        docs["operations"] = {"docs": [{"name": op, "source": f"https://docs.lumen.dev/docs/{op}.md"} for op in OPS]}
        skills["operations"] = {"skills": skills["operations"]["sdk"]}
        for item in docs["evals"]:
            item.update(surface="docs", start={})
            item["criteria"] = [{"text": "Says how", "source": f"https://docs.lumen.dev/docs/{op}#how"} for op in item["covers"]]
        for item in skills["evals"]:
            item["surface"] = "skills"
        for data, covers in ((docs, ["/docs/send.md"]), (skills, None)):
            self.assertEqual(errors(check_evals.check(data, offline=True) + check_evals.plan(data)), [])
            with tempfile.TemporaryDirectory() as ax:
                os.makedirs(os.path.join(ax, "setup"))
                with open(os.path.join(ax, "setup", "evals.json"), "w") as fh:
                    json.dump(data, fh)
                built = bundle.build(ax)
            self.assertEqual(built["evals"][0].get("covers"), covers)
            self.assertEqual([p for p in bundle.check(built) if ".covers" in p], [])

    def test_a_docs_evals_criteria_cite_the_pages_it_covers(self):
        data = surface()
        data["operations"] = {"docs": [{"name": op, "source": "https://docs.lumen.dev/sdk"} for op in OPS]}
        data["operations"]["docs"][0]["source"] = "https://docs.lumen.dev/made-up"
        data["evals"] = [ev("QS-01", ["send"], surface="docs"), ev("QS-02", ["verify"], surface="docs")]
        found = [e for e in errors(check_evals.plan(data)) if "criterion's source" in e[1]]
        self.assertEqual(found, [("QS-01", "covers 'send', but no criterion's source is its page: https://docs.lumen.dev/made-up")])

    def test_realism_and_shared_angles_warn(self):
        data = surface()
        self.assertIn(("-", "no realism scores: have a subagent grade the prompts (writing-evals.md)"), warnings(check_evals.plan(data)))
        data["evals"][0]["realism"] = 6
        data["evals"][4]["angle"] = data["evals"][5]["angle"]
        found = warnings(check_evals.plan(data))
        self.assertIn(("QS-01", "realism 6: rewrite the prompt"), found)
        self.assertIn(("sdk", f"WF-02, WF-03 share the angle {data['evals'][5]['angle']}"), found)

    def test_more_than_3_single_operation_workflows_warn(self):
        data = surface()
        for key in ("WF-01", "WF-02", "WF-03"):
            next(e for e in data["evals"] if e["key"] == key).update(covers=["send"], angle="errors")
        single = "workflows cover one operation"
        self.assertFalse([w for w in warnings(check_evals.plan(data)) if single in w[1]])
        next(e for e in data["evals"] if e["key"] == "WF-07").update(covers=["batch"], angle="bulk")
        self.assertIn(("sdk", "4 workflows cover one operation (WF-01, WF-02, WF-03, WF-07): keep it to 3, and chain operations in the rest"),
                      warnings(check_evals.plan(data)))

    def test_a_workflow_may_do_one_operation_the_hard_way(self):
        data = surface()
        for angle in ("errors", "bulk", "migration", "edge-case"):
            data["evals"][3].update(covers=["send"], angle=angle, start=PROJECT)
            self.assertEqual([e for e in errors(check_evals.plan(data)) if e[0] == "WF-01"], [])

    def test_realism_needs_every_score_and_who_gave_them(self):
        data = surface()
        for item in data["evals"][:-1]:
            item["realism"] = 9
        found = errors(check_evals.plan(data))
        self.assertIn(("-", "no realism score on 1 evals: WF-07"), found)
        self.assertIn(("-", "realism_by must be subagent or self"), found)
        data["evals"][-1]["realism"] = 9
        data["realism_by"] = "self"
        self.assertIn(("-", "realism scored by the agent that wrote the prompts: say why in realism_why_self"), errors(check_evals.plan(data)))
        data["realism_why_self"] = "No tool here starts a subagent."
        self.assertEqual(errors(check_evals.plan(data)), [])
        self.assertIn(("-", "realism scored by the agent that wrote the prompts"), warnings(check_evals.plan(data)))
        data["realism_by"] = "subagent"
        self.assertEqual(errors(check_evals.plan(data)), [])

    def test_picks_that_break_the_rules_warn(self):
        data = surface()
        for item in data["evals"]:
            item["run"] = item["key"] in {"WF-01", "WF-05"}
        found = warnings(check_evals.plan(data))
        for expected in ["the picks have no drift eval", "the picks have no quickstart", "WF-01 and WF-05 test the same operations the same way"]:
            self.assertIn(("sdk", expected), found)

    def by_key(self, data):
        return {e["key"]: e for e in data["evals"]}

    def test_every_eval_says_where_its_task_came_from(self):
        data = surface()
        evals = self.by_key(data)
        del evals["QS-01"]["origin"]
        evals["QS-02"]["origin"] = {"kind": "blog", "url": "https://lumen.dev/blog"}
        evals["WF-01"]["origin"] = {"kind": "issue", "url": "https://github.com/lumen/lumen-js/issues?q=send"}
        found = errors(check_evals.plan(data))
        needs = "origin needs a kind (change, docs, forum, issue) and the url the task came from"
        self.assertEqual(found, [
            ("QS-01", needs), ("QS-02", needs),
            ("WF-01", "origin must be one issue or discussion, not a list or a search: https://github.com/lumen/lumen-js/issues?q=send")])

    def test_a_surface_draws_on_real_questions_and_a_change(self):
        data = surface()
        evals = self.by_key(data)
        evals["WF-01"]["origin"] = evals["WF-04"]["origin"] = evals["QS-01"]["origin"]
        short = "1 evals come from a real question (issue or forum), of at least 2"
        self.assertEqual(errors(check_evals.plan(data)), [
            ("sdk", f"{short}: run find_questions.py --surface sdk first"),
            ("sdk", "no drift eval comes from a change: take one from the changelog, a release or a migration guide")])
        data["few_questions_why"] = {"sdk": "The repo has 3 issues, all typos."}
        self.assertEqual([m for _, m in errors(check_evals.plan(data, SEARCHED))],
                         ["no drift eval comes from a change: take one from the changelog, a release or a migration guide"])
        self.assertIn(("sdk", f"{short}: The repo has 3 issues, all typos."), warnings(check_evals.plan(data, SEARCHED)))

    def test_a_search_that_failed_or_found_plenty_is_no_reason_for_too_few_questions(self):
        data = surface()
        self.by_key(data)["WF-01"]["origin"] = self.by_key(data)["QS-01"]["origin"]
        data["few_questions_why"] = {"sdk": "GitHub's search was rate limited."}

        def problem(**changes):
            searches = {**SEARCHED["searches"]["sdk"], **changes.get("searches", {})}
            found = errors(check_evals.plan(data, {"searches": {"sdk": searches}, "threads": changes.get("threads", SEARCHED["threads"])}))
            return [m.split("at least 2: ")[1] for _, m in found]

        failed = {"status": "failed", "why": "rate limited"}
        self.assertEqual(problem(), [])
        self.assertEqual(problem(searches={"github": {"status": "skipped"}}), [])
        self.assertEqual(problem(searches={"github": failed}),
                         ["the GitHub search failed (rate limited): run find_questions.py --surface sdk again"])
        self.assertEqual(problem(searches={"stackoverflow": failed}),
                         ["the Stack Overflow and Exa searches failed: run find_questions.py --surface sdk again"])
        self.assertEqual(problem(threads=[{"surfaces": ["sdk"]}] * 10 + [{"surfaces": ["cli"]}]),
                         ["questions.json has 10 threads for it: use them, or search again with a --topic"])
        del data["few_questions_why"]
        self.assertEqual(problem(), ["say in few_questions_why.sdk what you found"])

    def test_every_evals_criteria_are_checked_and_fair(self):
        data = surface()
        del data["evals"][0]["unfair_criteria"]
        data["evals"][1]["unfair_criteria"] = [{"text": "Adds a plain-text copy", "why": "The prompt doesn't ask."}]
        del data["criteria_by"]
        found = errors(check_evals.plan(data))
        self.assertEqual(found, [
            ("-", 'criteria not checked on 1 evals: QS-01. Have a subagent do it ("Checking the criteria" in writing-evals.md)'),
            ("QS-02", "a correct answer could fail this criterion; change or drop it: Adds a plain-text copy"),
            ("-", "criteria_by must be subagent or self")])
        for item in data["evals"]:
            item["unfair_criteria"] = []
        data["criteria_by"] = "self"
        why = ("-", "criteria checked by the agent that wrote the prompts")
        self.assertEqual(errors(check_evals.plan(data)), [(why[0], why[1] + ": say why in criteria_why_self")])
        data["criteria_why_self"] = "No tool here starts a subagent."
        self.assertEqual(errors(check_evals.plan(data)), [])
        self.assertIn(why, warnings(check_evals.plan(data)))

    def test_two_workflows_and_every_migration_start_from_a_project(self):
        data = surface()
        evals = self.by_key(data)
        evals["WF-06"]["start"] = {"repository": None, "setup_commands": []}  # an earlier run's shape; its angle is edge-case
        evals["WF-01"].update(angle="migration", start={"setup_commands": ["npm init -y > /dev/null && npm install lumen@3"]})
        self.assertEqual(errors(check_evals.plan(data)), [
            ("sdk", "1 workflows start from a project, of at least 2: have setup_commands write the code the task "
                    "changes (an install alone isn't a project)"),
            ("WF-01", "a migration needs the old code to migrate: write it in setup_commands")])
        for item in data["evals"]:
            item["surface"] = "docs"  # docs evals only answer a question
        data["operations"]["docs"] = data["operations"]["sdk"]
        self.assertEqual([(key, msg.split(":")[0]) for key, msg in errors(check_evals.plan(data))],
                         [(key, "a docs eval only answers a question, so its setup_commands never run") for key in ("WF-01", "WF-04")])
        for item in data["evals"]:
            item.pop("start", None)
        self.assertEqual(errors(check_evals.plan(data)), [])

    def test_what_counts_as_a_project(self):
        def project(*commands):
            return check_evals.has_project({"start": {"setup_commands": list(commands)}})

        for setup in ["npm init -y >/dev/null && npm install resend-cli@2.34.0 >/dev/null", "npm install", "npm ci",
                      "pnpm add lumen", "pip install lumen==5", ".venv/bin/pip install -q django", "mkdir -p src",
                      "DISABLE_TELEMETRY=1 npx -y skills add lumen/skills --skill '*'", "git init -q", "python3 -m venv .venv",
                      "curl -fsSL https://lumen.dev/install.sh | bash", "brew install lumen", "npx --yes skills@latest add lumen/skills"]:
            self.assertFalse(project(setup), setup)
        for setup in ["npx -y create-next-app@latest . --yes", "npm create vite@latest . -- --template react-ts",
                      "npm init vite@latest app", "printf 'lumen==5\\n' > requirements.txt", "git clone https://github.com/x/y .",
                      "mkdir -p src && cat > src/a.js <<'X'\nold()\nX"]:
            self.assertTrue(project(setup), setup)
        self.assertFalse(check_evals.has_project({}))

    def test_mcp_evals_check_the_result_too(self):
        data = surface()
        data["operations"]["mcp"] = data["operations"]["sdk"]
        for item in data["evals"]:
            item["surface"] = "mcp"
            item["criteria"] = [{"text": "Calls list_bounces"}, {"text": "Reports last week's bounces only"}]
        self.assertEqual(errors(check_evals.plan(data)), [])
        data["evals"][0]["criteria"] = [{"text": "Reports the bounces"}]
        data["evals"][1]["criteria"] = [{"text": "Calls list_bounces"}, {"text": "Uses get_bounce"}]
        self.assertEqual(errors(check_evals.plan(data)), [
            ("QS-01", "an mcp eval needs at least 2 criteria, one of them on the result"),
            ("QS-02", "every criterion is a tool call: add one on what the user ends up with")])

    def test_what_counts_as_a_tool_call(self):
        tools = ["send-email", "search", "read-only mode"]
        for text in ["Calls list_bounces", "Invokes search", "Uses get_bounce", "Uses send-email once per recipient",
                     "Uses the docs search tool", "Runs in read-only mode"]:
            self.assertTrue(check_evals.is_tool_call(text, tools), text)
        for text in ["Uses only last week's bounces in the answer", "Calls out that the domain is unverified",
                     "Runs to at most 5 rows", "Picks the newest search result", "Reports 3 bounces from list_bounces"]:
            self.assertFalse(check_evals.is_tool_call(text, tools), text)

    def test_docs_operations_need_their_page_and_docs_evals_their_own_pages(self):
        data = surface()
        docs = json.loads(json.dumps(data["evals"]))
        for n, item in enumerate(docs):
            item.update(surface="docs", key=item["key"][:3] + str(n + 11), start={})
        docs[0]["criteria"] = [{"text": "Says 3 days", "source": "https://docs.lumen.dev/retries"}]
        data["evals"] += docs
        data["operations"]["docs"] = [{"name": "send"}] + data["operations"]["sdk"][1:]
        found = check_evals.plan(data)
        self.assertEqual(errors(found), [
            ("docs", "operations.docs 'send' needs its docs page in source: Lightsage ties the eval to that page")])
        shared = [m for key, m in warnings(found) if "check only pages" in m]
        self.assertEqual(len(shared), 1)
        self.assertNotIn("QS-11", shared[0])
        self.assertIn("QS-12", shared[0])

    def test_a_docs_eval_counts_only_links_to_the_products_own_site(self):
        def found(text):
            item = ev("QS-01", ["send"], criteria=[{"text": text, "source": "https://docs.lumen.dev/x"}])
            return [m for _, m in errors(check_evals.surface_rules("docs", [item], [], ["lumen mail", "lumen"]))]
        for text in ["Every URL the answer links outside code blocks loads", "Any docs link in the answer loads, none returns 404",
                     "Every page the answer links to loads"]:
            self.assertIn("someone else's site", "".join(found(text)), text)
        for text in ["Every link to Lumen Mail's own site loads", "Says to use the raw body", "Says a signed URL works for 1 hour",
                     "States the webhook URL must return 200", "Says a deleted short link returns 404"]:
            self.assertEqual(found(text), [], text)

    def test_code_the_prompt_says_is_there_must_be_there(self):
        def words(prompt, start=None):
            return check_evals.missing_code({"prompts": [prompt], "start": start or {}}, ["lumen mail", "lumen"])
        for prompt, said in [
            ("Add Google sign-in to my React app with Lumen.", "my React app"),
            ("My Express API checks a Lumen flag on every request.", "My Express API"),
            ("This script that emails all our users with Lumen gets 429s. Fix it.", "This script"),
            ("Add Lumen to a plain Vite JavaScript app so sends are tracked.", "Add Lumen to a plain Vite JavaScript app"),
        ]:
            self.assertEqual(words(prompt), said)
            self.assertIsNone(words(prompt, PROJECT))
            self.assertEqual(words(prompt, {"setup_commands": ["npm install lumen"]}), said)
        for prompt in ["Add Lumen to a new Next.js app.", "Write a script that prints every user in my Lumen app.",
                       "Use the Lumen SDK to list my projects in a new script.", "Run a Lumen query against my database.",
                       "Write a Node script that sends with Lumen.", "Write a script that rotates my API key with Lumen.",
                       "Check our API token works with Lumen from Python.", "Use my project ID to list Lumen logs.",
                       "Use the Lumen API to add a domain to a project.", "Add a teammate to an existing project with Lumen.",
                       "Using the Lumen API, add a role for my app on a branch.",
                       "Create a Lumen project in my organization through the API.",
                       "Write a Node script that lists my invoices, then make this script retry on 429."]:
            self.assertIsNone(words(prompt), prompt)

    def test_a_rerun_warns_when_surface_or_first_prompt_changed(self):
        before = surface()
        after = surface()
        after["evals"][0]["prompts"] = ["Send a mail with Lumen Mail."]
        after["evals"][1]["surface"] = "api"
        after["evals"] = after["evals"][:-1]
        found = check_evals.compare(after, before)
        new = "Lightsage will add it as a new eval with no history and keep the old one"
        self.assertEqual(errors(found), [])
        self.assertIn(("QS-01", f"first prompt changed since the last run: {new}"), warnings(found))
        self.assertIn(("QS-02", f"surface changed from sdk since the last run: {new}"), warnings(found))
        self.assertIn(("WF-07", "dropped since the last run"), warnings(found))

    def test_a_rerun_matches_evals_by_id(self):
        before = surface()
        for n, item in enumerate(before["evals"]):
            item["id"] = f"ev_{n}"
        after = json.loads(json.dumps(before))
        after["evals"][0]["prompts"] = ["Send a mail with Lumen Mail."]  # reworded in place
        after["evals"][1]["id"] = "ev_new"  # re-added instead of edited
        after["evals"][2]["key"] = "QS-09"  # renumbered, same id
        after["evals"] = after["evals"][:-1]
        found = check_evals.compare(after, before)
        self.assertEqual(
            errors(found),
            [("QS-02", "its id changed from ev_1, so Lightsage will add it as a new eval with no history "
                       "and keep the old one: edit the eval in place and keep its id")],
        )
        self.assertIn(("QS-01", f"first prompt changed since the last run: {check_evals.UPDATED_IN_LIGHTSAGE}"),
                      warnings(found))
        self.assertIn(("WF-07", "ev_9 dropped since the last run"), warnings(found))
        self.assertNotIn("QS-09", [key for key, _ in warnings(found)])

    def test_ids_must_be_well_formed_and_unique(self):
        data = surface()
        data["evals"][0]["id"] = "ev_1"
        data["evals"][1]["id"] = "ev_1"
        data["evals"][2]["id"] = "has spaces"
        found = errors(check_evals.check(data, offline=True))
        self.assertIn(("QS-02", "id ev_1 is on another eval too: each eval keeps its own"), found)
        self.assertIn("QS-03", [key for key, _ in found])


class PickTest(unittest.TestCase):
    def pick(self, data, *args):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "evals.json")
            with open(path, "w") as fh:
                json.dump(data, fh)
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                code = pick_evals.main([path, *args])
            with open(path) as fh:
                saved = json.load(fh)
        picked = sorted(e["key"] for e in saved["evals"] if e.get("run"))
        self.saved = saved
        return code, picked, out.getvalue()

    def test_every_eval_gets_an_id_that_never_changes(self):
        data = surface()
        data["evals"][0]["id"] = "ev_kept"
        self.pick(data)
        ids = [e["id"] for e in self.saved["evals"]]
        self.assertEqual(ids[0], "ev_kept")
        self.assertEqual(len(set(ids)), len(ids))
        self.assertTrue(all(check_evals.ID_RE.match(i) for i in ids))
        self.pick(self.saved)
        self.assertEqual([e["id"] for e in self.saved["evals"]], ids)

    def test_picks_follow_the_rules_and_never_change(self):
        # WF-05 scores as high as WF-01 but covers the same operations; the drift eval and a quickstart come first.
        code, picked, out = self.pick(surface())
        self.assertEqual(code, 0)
        self.assertEqual(picked, ["QS-01", "WF-01", "WF-02", "WF-03", "WF-04"])
        self.assertEqual(self.pick(surface())[1], picked)
        self.assertEqual(json.loads(out)["picked"], 5)
        self.assertEqual(errors(check_evals.plan({**surface(), "evals": [
            {**e, "run": e["key"] in picked} for e in surface()["evals"]]})), [])

    def test_a_quickstart_and_a_hard_workflow_on_one_operation_are_both_picked(self):
        data = surface()
        evals = {e["key"]: e for e in data["evals"]}
        evals["WF-01"].update(covers=["send"], angle="errors")
        evals["WF-05"].update(covers=["send"], angle="errors")  # scores 9, kept out only as a copy of WF-01
        picked = self.pick(data)[1]
        self.assertIn("QS-01", picked)
        self.assertIn("WF-01", picked)
        self.assertNotIn("WF-05", picked)

    def test_user_changes(self):
        self.assertEqual(self.pick(surface(), "--count", "sdk=3")[1], ["QS-01", "WF-01", "WF-04"])
        self.assertEqual(self.pick(surface(), "--add", "WF-06", "--drop", "QS-01")[1], ["WF-01", "WF-02", "WF-03", "WF-04", "WF-06"])
        self.assertEqual(self.pick(surface(), "--add", "WF-99")[0], 1)


    def test_an_eval_passed_without_the_docs_is_not_picked(self):
        data = surface()
        for item in data["evals"]:
            if item["key"] in ("WF-01", "WF-04", "QS-01"):
                item["without_docs"] = {"result": "pass", "correct": True}
        picked = self.pick(data)[1]
        self.assertEqual(picked, ["QS-02", "WF-02", "WF-03", "WF-05", "WF-06"])
        self.assertIn("WF-01", self.pick(data, "--add", "WF-01")[1])
        for item in data["evals"][3:]:
            item["without_docs"] = {"result": "pass", "correct": True}
        self.assertEqual(self.pick(data)[1], ["QS-02", "QS-03"])  # fewer, not padded


def pretested(ax, data):
    """What pretest.py and its graders leave for evals that are ready to run."""
    saved = {"setup": {}, "answers": {}, "grades": {}}
    for item in data["evals"]:
        key = item["key"]
        if pretest.commands(item):
            saved["setup"][key] = {"id": pretest.setup_id(item), "ok": True, "files": {"send.js": "old()"}}
        saved["answers"][key] = {"id": pretest.answer_id(item), "agent": "codex"}
        item["without_docs"] = {"result": "fail", "correct": False, "why": "Used v3."}
        fields = ["without_docs"]
        folders = [pretest.ANSWERS]
        if item.get("run"):
            item["known_good"] = {"result": "pass"}
            folders.append(pretest.KNOWN_GOOD)
            fields.append("known_good")
        for folder in folders:
            os.makedirs(os.path.join(ax, "setup", folder), exist_ok=True)
            with open(os.path.join(ax, "setup", folder, f"{key}.md"), "w") as fh:
                fh.write("An answer.")
        saved["grades"][key] = {field: pretest.grade_id(ax, item, field) for field in fields}
    with open(os.path.join(ax, "setup", pretest.FILE), "w") as fh:
        json.dump(saved, fh)


class ApprovalTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        d = self.dir.name
        os.makedirs(os.path.join(d, "setup"))
        os.makedirs(os.path.join(d, "runs", "2026-12-21"))
        self.evals = os.path.join(d, "setup", "evals.json")
        self.specs = os.path.join(d, "runs", "2026-12-21", "specs.json")
        self.brand = os.path.join(d, "brand.json")
        data = surface()
        for item in data["evals"]:
            item["run"] = item["key"] == "QS-01"
        pretested(d, data)
        self.write(self.evals, data)
        self.write(self.brand, {"name": "Lumen Mail", "domain": "lumen.dev", "agents": ["codex"], "runners": {"codex": "cli"}})
        self.write(self.specs, [{"id": "QS-01", "agent": "codex", "mode": "build", "prompt": "QS-01 with Lumen Mail."}])

    def tearDown(self):
        self.dir.cleanup()

    def write(self, path, data):
        with open(path, "w") as fh:
            json.dump(data, fh)

    def run_quietly(self, fn, args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return fn(args)

    def estimate(self, *extra):
        return self.run_quietly(estimate_runs.main, [self.specs, "--brand", self.brand, "--evals", self.evals,
                                                     "--prompts", os.path.join(self.dir.name, "none.json"), *extra])

    def test_quick_check_through_approval_and_full_continuation(self):
        ax = self.dir.name
        run = os.path.dirname(self.specs)
        brand = {"name": "Lumen Mail", "domain": "lumen.dev", "check_mode": "quick",
                 "agents": ["claude-code"], "surfaces": ["sdk"], "quick_surface": "sdk",
                 "auto": {"reply": "yes", "max_runs": 10}}
        self.write(self.brand, brand)
        data = surface()
        items = [data["evals"][i] for i in (0, 3, 6)]
        data["evals"] = items
        data["operations"]["sdk"] = [{"name": op} for op in ("send", "events", "templates")]
        items[0]["origin"] = ISSUE
        items[1]["start"] = PROJECT
        for item in items:
            item["run"] = True
        pretested(ax, data)
        self.write(self.evals, data)
        self.write(os.path.join(ax, "setup", "prompts.json"), {"prompts": [{"text": "Which provider?"}]})

        self.assertEqual(self.run_quietly(pick_evals.main, [self.evals]), 0)
        specs, _ = make_specs.make(ax, run)
        self.assertEqual([s["id"] for s in specs], [ev["key"] for ev in items])
        self.write(self.specs, specs)
        self.assertEqual(self.estimate("--approve-auto"), 1)
        self.assertEqual(self.estimate("--approve", "Run these three"), 0)
        quick_bundle = bundle.build(ax)
        self.assertEqual(quick_bundle["prompts"], [])
        for invalid in (specs + specs[:1], [dict(specs[0], agent="codex"), *specs[1:]],
                        [*specs, dict(specs[0], id="P-01")]):
            self.write(self.specs, invalid)
            self.assertEqual(self.estimate("--approve", "yes"), 1)
        self.write(self.brand, dict(brand, check_mode="full"))
        self.assertEqual(self.run_quietly(pick_evals.main, [self.evals]), 0)
        full_bundle = bundle.build(ax)
        self.assertEqual(full_bundle["evals"], quick_bundle["evals"])
        self.assertEqual(make_specs.make(ax, run)[0][0]["id"], "P-01")
        self.assertTrue(full_bundle["prompts"])

    def test_runners_need_approval_of_exactly_these_specs(self):
        self.assertEqual(self.run_quietly(run_agent.main, [self.specs, "--brand", self.brand]), 1)
        self.assertEqual(self.run_quietly(run_agent.main, [self.specs, "--brand", self.brand, "--dry-run"]), 0)
        self.assertEqual(self.estimate("--approve", "yes, run them"), 0)
        with open(approval.path_for(self.specs)) as fh:
            self.assertEqual(json.load(fh)["reply"], "yes, run them")
        self.assertEqual(self.run_quietly(run_agent.main, [self.specs, "--brand", self.brand]), 0)
        out = os.path.join(self.dir.name, "runs", "lightsage.yaml")
        self.assertEqual(self.run_quietly(cli_runs.main, ["config", self.specs, "--brand", self.brand, "--evals", self.evals, "--out", out]), 0)

        self.write(self.specs, [{"id": "QS-01", "agent": "codex", "mode": "build", "prompt": "Changed."}])
        self.assertEqual(self.run_quietly(run_agent.main, [self.specs, "--brand", self.brand]), 1)
        self.assertEqual(self.run_quietly(cli_runs.main, ["config", self.specs, "--brand", self.brand, "--evals", self.evals, "--out", out]), 1)

    def test_specs_must_match_the_picks(self):
        self.write(self.specs, [{"id": "QS-02", "agent": "codex", "mode": "build", "prompt": "x"}])
        self.assertEqual(self.estimate(), 1)
        with open(self.specs) as fh, open(self.evals) as ev_fh:
            self.assertEqual(approval.unpicked(json.load(fh), json.load(ev_fh)),
                             ["QS-02 has a spec but isn't marked run: true", "QS-01 is marked run: true but has no spec"])

    def test_rerun_allows_only_a_subset_of_picks(self):
        with open(self.evals) as fh:
            data = json.load(fh)
        data["evals"][1]["run"] = True
        self.write(self.evals, data)
        self.assertEqual(self.estimate("--approve", "yes"), 1)
        self.write(approval.path_for(self.specs), {})  # approved once already
        self.assertEqual(self.estimate("--rerun", "--approve", "rerun QS-01"), 0)
        self.assertEqual(self.run_quietly(run_agent.main, [self.specs, "--brand", self.brand]), 0)
        data["evals"][0]["run"] = False
        self.write(self.evals, data)
        self.assertEqual(self.estimate("--rerun", "--approve", "yes"), 1)

    def test_a_first_run_needs_the_pretest_and_a_rerun_does_not(self):
        os.remove(os.path.join(self.dir.name, "setup", pretest.FILE))
        self.assertEqual(self.estimate("--approve", "yes"), 1)
        self.assertEqual(self.estimate("--rerun", "--approve", "yes"), 1)  # nothing ran before it
        self.write(os.path.join(os.path.dirname(self.specs), approval.ONLY), ["QS-01"])
        self.assertEqual(self.estimate("--approve", "yes"), 1)
        os.makedirs(os.path.join(self.dir.name, "runs", "2026-12-20"))
        self.write(os.path.join(self.dir.name, "runs", "2026-12-20", approval.FILE), {})
        self.assertEqual(self.estimate("--approve", "yes"), 0)
        self.assertEqual(self.estimate("--rerun", "--approve", "yes"), 0)

    def test_approval_checks_the_evals_again(self):
        with open(self.evals) as fh:
            data = json.load(fh)
        data["evals"][0]["prompts"] = ["Send a receipt."]  # doesn't name the product
        self.write(self.evals, data)
        self.assertEqual(self.estimate("--approve", "yes"), 1)
        self.assertFalse(os.path.exists(approval.path_for(self.specs)))

    def test_auto_mode_approves_within_its_run_limit(self):
        self.assertEqual(self.estimate("--approve-auto"), 1)  # the user didn't choose auto mode
        self.assertFalse(os.path.exists(approval.path_for(self.specs)))

        brand = {"name": "Lumen Mail", "domain": "lumen.dev", "agents": ["codex"], "runners": {"codex": "cli"},
                 "auto": {"reply": "yes, use the defaults", "max_runs": 1, "agreed_at": "2026-12-20T09:00:00Z"}}
        self.write(self.brand, brand)
        self.assertEqual(self.estimate("--approve-auto"), 0)
        with open(approval.path_for(self.specs)) as fh:
            saved = json.load(fh)
        self.assertEqual(saved["reply"], "auto: yes, use the defaults")
        self.assertTrue(saved["auto"])
        self.assertEqual(self.run_quietly(run_agent.main, [self.specs, "--brand", self.brand]), 0)

    def test_auto_mode_stops_over_the_limit_and_on_a_rerun(self):
        os.remove(self.specs)
        self.write(self.specs, [{"id": "QS-01", "agent": "codex", "mode": "build", "prompt": "QS-01 with Lumen Mail."},
                                {"id": "P-01", "agent": "codex", "mode": "answer", "prompt": "Which email API?"}])
        brand = {"name": "Lumen Mail", "domain": "lumen.dev", "agents": ["codex"], "runners": {"codex": "cli"},
                 "auto": {"reply": "yes", "max_runs": 1}}
        self.write(self.brand, brand)
        self.assertEqual(self.estimate("--approve-auto"), 1)  # 2 runs, limit 1
        self.assertFalse(os.path.exists(approval.path_for(self.specs)))

        brand["auto"]["max_runs"] = 2
        self.write(self.brand, brand)
        self.assertEqual(self.estimate("--rerun", "--approve-auto"), 1)
        self.assertFalse(os.path.exists(approval.path_for(self.specs)))
        self.assertEqual(self.estimate("--approve-auto"), 0)
        rerun = os.path.join(self.dir.name, "runs", "2026-12-22", "specs.json")
        os.makedirs(os.path.dirname(rerun))
        with open(self.specs) as fh:
            self.write(rerun, json.load(fh))
        self.specs = rerun
        self.assertEqual(self.estimate("--approve-auto"), 1)  # a rerun asks again
        self.assertEqual(self.estimate("--approve", "yes, rerun them"), 0)

    def test_auto_and_a_reply_cannot_both_approve(self):
        with self.assertRaises(SystemExit):
            self.estimate("--approve", "yes", "--approve-auto")

    def test_bundle_build_refuses_setup_errors(self):
        with open(self.evals) as fh:
            data = json.load(fh)
        data["evals"][0]["prompts"] = ["See https://docs.lumen.dev with Lumen Mail."]
        self.write(self.evals, data)
        problems = bundle.setup_problems(self.dir.name)
        self.assertIn("setup: QS-01: prompt has a URL", problems)


if __name__ == "__main__":
    unittest.main()
