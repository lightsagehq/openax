"""Run from the repo root: python3 -I -m unittest discover -s tests/scripts"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SCRIPT = os.path.join(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "skills", "openax", "scripts"), "picks.py")


class Site(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        host = f"http://{self.headers['Host']}"
        pages = ["/docs/quickstart", "/docs/api/webhooks", "/docs/auth"]
        if self.path == "/sitemap.xml":
            body = "<urlset>" + "".join(f"<url><loc>{host}{p}</loc></url>" for p in pages) + "</urlset>"
            status = 200
        elif self.path in pages:
            body, status = "<html><body>ok</body></html>", 200
        else:
            body, status = "not found", 404
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def run(*args):
    proc = subprocess.run([sys.executable, "-I", SCRIPT, *args], capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


class PicksTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.tmp = tempfile.mkdtemp()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_urls_in_code_blocks_are_not_citations(self):
        folder = tempfile.mkdtemp()
        gone, cited = f"{self.base}/docs/gone", f"{self.base}/docs/auth"
        text = (f"See [auth]({cited}).\n\n1. Config:\n\n   ```ts\n   source: '{gone}/1'\n   ```\n\n~~~~\n~~~\n{gone}/2\n~~~~\n"
                f"> ```\n> {gone}/3\n> ```\n\n```npm i```\nAnd {self.base}/docs/quickstart\n\n```\n{gone}/4\n")
        with open(os.path.join(folder, "answer.md"), "w") as fh:
            fh.write(text)
        out = os.path.join(folder, "cited.json")
        run("urls", folder, "--domain", "127.0.0.1", "--out", out)
        with open(out) as fh:
            saved = fh.read()
        self.assertNotIn("/docs/gone", saved)
        self.assertIn(cited, saved)
        self.assertIn("/docs/quickstart", saved)

    def test_urls_finds_broken_links_on_own_domain(self):
        answers = os.path.join(self.tmp, "answers", "claude-code")
        os.makedirs(answers)
        with open(os.path.join(answers, "p01.md"), "w") as fh:
            fh.write(
                f"Use Lumen. See [the quickstart]({self.base}/docs/quickstart) and "
                f"{self.base}/docs/webhooks. Also https://github.com/example/repo.\n"
            )
        with open(os.path.join(answers, "p02.md"), "w") as fh:
            fh.write(f"Docs: {self.base}/docs/quickstart, and auth at ({self.base}/docs/authentication).\n")
        out = os.path.join(self.tmp, "urls.json")
        stdout = run("urls", os.path.dirname(answers), "--domain", "127.0.0.1", "--out", out)
        with open(out) as fh:
            data = json.load(fh)
        own = data["own_urls"]
        self.assertEqual(own[f"{self.base}/docs/quickstart"]["status"], 200)
        self.assertEqual(sorted(own[f"{self.base}/docs/quickstart"]["cited_in"]), ["claude-code/p01.md", "claude-code/p02.md"])
        self.assertEqual(own[f"{self.base}/docs/webhooks"]["status"], 404)
        self.assertEqual(own[f"{self.base}/docs/webhooks"]["closest_real_page"], f"{self.base}/docs/api/webhooks")
        self.assertIn(f"{self.base}/docs/authentication", data["own_broken"])
        self.assertEqual(dict(data["other_domains"]), {"github.com": 1})
        self.assertIn("closest real page", stdout)

    def test_tally(self):
        results = {
            "brand": "Lumen",
            "competitors": ["Keystone"],
            "answers": [
                {"id": "p01", "agent": "claude-code", "kind": "choose", "style": "category", "prompt": "best auth api", "picked": "Lumen", "named": ["Lumen", "Keystone"]},
                {"id": "p02", "agent": "claude-code", "kind": "build", "prompt": "add sso", "picked": "Keystone", "named": ["Keystone"]},
                {"id": "p03", "agent": "claude-code", "kind": "choose", "style": "problem", "prompt": "auth for b2b", "picked": None, "named": []},
                {"id": "p04", "agent": "claude-code", "kind": "choose", "prompt": "auth for a side project", "picked": "Gatehouse", "named": ["Gatehouse", "Lumen"]},
                {"id": "b01", "agent": "claude-code", "kind": "branded", "prompt": "how do I use Lumen", "wrong_facts": ["says the free plan has 10k users; it has 1k"]},
            ],
        }
        path = os.path.join(self.tmp, "results.json")
        with open(path, "w") as fh:
            json.dump(results, fh)
        out = os.path.join(self.tmp, "summary.json")
        stdout = run("tally", path, "--out", out)
        with open(out) as fh:
            s = json.load(fh)["agents"]["claude-code"]
        self.assertEqual(s["picking_answers"], 4)
        self.assertEqual(s["brand_picked"], 1)
        self.assertEqual(s["lost"], ["p02", "p04"])
        self.assertEqual(s["brand_not_named"], ["p02", "p03"])
        self.assertEqual(s["wrong_facts"], 1)
        self.assertEqual(s["picked_but_not_a_competitor"], {"Gatehouse": 1})
        self.assertIn("Lumen picked in 1 of 4 answers", stdout)
        self.assertEqual(s["by_style"], {
            "category": {"answers": 1, "brand_picked": 1, "nobody_picked": 0},
            "problem": {"answers": 1, "brand_picked": 0, "nobody_picked": 1},
        })
        self.assertIn("problem prompts: Lumen picked in 0 of 1; nobody picked in 1.", stdout)
        self.assertIn("Picked but not a listed competitor: Gatehouse (1)", stdout)


class HostMatchTest(unittest.TestCase):
    def test_own_domain_matching(self):
        sys.path.insert(0, os.path.dirname(SCRIPT))
        import picks

        self.assertTrue(picks.host_matches("www.resend.com", ["resend.com"]))
        self.assertTrue(picks.host_matches("docs.resend.com:443", ["resend.com"]))
        # A competitor's lookalike domain must not count as the brand's own.
        self.assertFalse(picks.host_matches("notresend.com", ["resend.com"]))
        self.assertFalse(picks.host_matches("resend.com.evil.test", ["resend.com"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
