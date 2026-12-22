from __future__ import annotations

import os
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "skills", "openax", "scripts"))

import check_evals  # noqa: E402

LIVE = {"/docs/quickstart", "/npm/@lumen%2Fnextjs", "/npm/authkit-next", "/pypi/lumen/json"}


class Site(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_response(200 if self.path in LIVE else 404)
        self.send_header("Content-Length", "0")
        self.end_headers()


class CheckEvalsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.base = base
        cls.saved = dict(check_evals.PACKAGE_URLS)
        check_evals.PACKAGE_URLS.update({"npm": base + "/npm/{}", "pypi": base + "/pypi/{}/json"})

    @classmethod
    def tearDownClass(cls):
        check_evals.PACKAGE_URLS.update(cls.saved)
        cls.server.shutdown()
        cls.server.server_close()

    def evals(self, *items):
        return {"product": "Lumen Auth", "aliases": ["Lumen"], "evals": list(items)}

    def test_good_eval_passes(self):
        good = {
            "key": "QS-01",
            "surface": "sdk",
            "agents": ["claude-code"],
            "prompts": ["Add email and password sign-in to a new Next.js app with Lumen Auth."],
            "criteria": [
                {"text": "Uses the Next.js SDK", "source": f"{self.base}/docs/quickstart", "package": "npm:@lumen/nextjs"},
                {"text": "Python SDK", "source": f"{self.base}/docs/quickstart", "package": "pypi:lumen"},
            ],
        }
        self.assertEqual(check_evals.check(self.evals(good)), [])

    def test_every_cli_eval_has_the_same_rule_on_unknown_flags(self):
        rule = {"text": check_evals.CLI_FAIL, "source": "https://docs.lumen.dev/cli"}
        evals = [{"key": "QS-01", "fail_criteria": [rule]}, {"key": "QS-02", "fail_criteria": [{"text": "Runs lumen push"}]}, {"key": "QS-03"}]
        found = check_evals.surface_rules("cli", evals, [])
        self.assertEqual(found, [("error", "cli", f"QS-02, QS-03 need this in fail_criteria, word for word: {check_evals.CLI_FAIL}")])
        self.assertEqual(check_evals.surface_rules("sdk", evals, []), [])
        with open(os.path.join(os.path.dirname(check_evals.__file__), "..", "references", "surfaces", "cli.md"), encoding="utf-8") as fh:
            self.assertIn(f"> {check_evals.CLI_FAIL}\n", fh.read())

    def test_problems_are_reported(self):
        bad = {
            "key": "QS-1",
            "surface": "website",
            "prompts": ["Use the Acme docs to call `createUser()` from authkit-next, see https://x.test."],
            "criteria": [
                {"text": "Uses the SDK", "source": f"{self.base}/docs/gone", "package": "npm:authkit-next"},
                {"text": "No source"},
            ],
            "fail_criteria": [{"text": "Old package", "source": f"{self.base}/docs/quickstart", "package": "npm:lumen-old"}],
        }
        data = self.evals(bad)
        found = check_evals.check(data)
        messages = {(level, msg.split(":")[0]) for level, _eid, msg in found}
        for expected in [
            ("error", "no agents to run the eval on"),
            ("error", "key must look like QS-01 or WF-01"),
            ("error", "surface must be one of api, cli, custom, docs, mcp, sdk, skills"),
            ("error", "prompt doesn't name the product"),
            ("error", "prompt has a URL"),
            ("error", "prompt names the package authkit-next, which a criterion looks for"),
            ("error", "no source for"),
            ("error", "source returns 404"),
            ("warning", "prompt has code in backticks"),
            ("warning", 'prompt opens with "use the ... docs to"'),
            ("warning", "package not found"),  # a fail_if package only warns
        ]:
            self.assertIn(expected, messages)

    def test_a_missing_origin_page_is_an_error_and_a_blocked_one_warns(self):
        def ev(key, url):
            return {"key": key, "surface": "sdk", "agents": ["codex"], "prompts": ["Send with Lumen."],
                    "origin": {"kind": "forum", "url": url},
                    "criteria": [{"text": "Uses the SDK", "source": f"{self.base}/docs/quickstart"}]}

        gone, blocked = f"{self.base}/t/gone", "http://127.0.0.1:1/t/1"
        found = check_evals.check(self.evals(ev("QS-01", gone), ev("QS-02", blocked), ev("QS-03", f"{self.base}/docs/quickstart")))
        self.assertEqual(found, [("error", "QS-01", f"origin returns 404: {gone}"),
                                 ("warning", "QS-02", f"couldn't open its origin (no response): {blocked}")])

    def test_mix_per_surface(self):
        def evals(surface, qs, wf):
            return [{"key": f"QS-{i:02}", "surface": surface} for i in range(qs)] + [
                {"key": f"WF-{i:02}", "surface": surface} for i in range(wf)
            ]

        found = check_evals.mix(evals("sdk", 3, 7) + evals("api", 4, 6) + evals("cli", 1, 1) + evals("custom", 1, 0))
        self.assertEqual([eid for _level, eid, _msg in found], ["cli"])
        self.assertIn("1 quickstarts and 1 workflows", found[0][2])

    def test_mix_in_a_quick_check(self):
        quick = [{"key": "QS-01", "surface": "sdk"}, {"key": "WF-01", "surface": "sdk"}, {"key": "WF-02", "surface": "sdk"}]
        self.assertEqual(check_evals.mix(quick, quick=True), [])
        self.assertEqual(len(check_evals.mix(quick)), 1)
        found = check_evals.mix(quick[:2], quick=True)
        self.assertEqual(found, [("warning", "sdk", "1 quickstarts and 1 workflows; a quick check writes 1 quickstart and 2 workflows")])

    def test_quick_picks_skip_the_mix_rules(self):
        evals = [{"key": "QS-01", "surface": "sdk", "run": False, "drift": True, "covers": ["send"]},
                 {"key": "WF-01", "surface": "sdk", "run": False, "covers": ["verify"]},
                 {"key": "WF-02", "surface": "sdk", "run": True, "covers": ["contacts"]}]
        self.assertEqual(check_evals.pick_rules("sdk", evals, quick=True), [])
        self.assertEqual({msg for _l, _s, msg in check_evals.pick_rules("sdk", evals)},
                         {"the picks have no drift eval", "the picks have no quickstart", "the picks have fewer than 2 workflows"})

    def test_quick_mode_comes_from_brand_json(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as ax:
            os.makedirs(os.path.join(ax, "setup"))
            path = os.path.join(ax, "setup", "evals.json")
            self.assertFalse(check_evals.is_quick(path))
            with open(os.path.join(ax, "brand.json"), "w", encoding="utf-8") as fh:
                json.dump({"check_mode": "quick"}, fh)
            self.assertTrue(check_evals.is_quick(path))


if __name__ == "__main__":
    unittest.main()
