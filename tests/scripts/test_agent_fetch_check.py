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

SCRIPT = os.path.join(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "skills", "openax", "scripts"), "agent_fetch_check.py")

LONG_TEXT = " ".join(["Install the SDK and call the API with your key."] * 30)


class Site(BaseHTTPRequestHandler):
    slowed_down = False

    def log_message(self, *args):  # keep test output quiet
        pass

    def send(self, status, body, ctype="text/html; charset=utf-8"):
        data = body.encode()
        self.send_response(status)
        if status == 429:
            self.send_header("Retry-After", "0")
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        ua = self.headers.get("User-Agent", "")
        accept = self.headers.get("Accept", "")
        host = f"http://{self.headers['Host']}"
        path = self.path.split("?")[0]
        if self.headers["Host"].startswith("localhost"):
            # The product's main site: only it has an AGENTS.md.
            if path == "/AGENTS.md":
                return self.send(200, "# Example for coding agents\n\nInstall it with npm.\n", "text/markdown")
            return self.send(404, "<html><body>Not found</body></html>")
        if path == "/old-docs":
            self.send_response(301)
            self.send_header("Location", f"{host}/docs/")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if path == "/robots.txt":
            return self.send(200, f"User-agent: ChatGPT-User\nDisallow: /docs/\n\nSitemap: {host}/sitemap.xml\n", "text/plain")
        if path == "/sitemap.xml":
            locs = "".join(f"<url><loc>{host}{p}</loc></url>" for p in ("/docs/", "/docs/quickstart", "/docs/auth", "/docs/limits", "/pricing"))
            return self.send(200, f'<?xml version="1.0"?><urlset>{locs}</urlset>', "application/xml")
        if path == "/llms.txt":
            return self.send(200, f"# Example\n\n- [Quickstart]({host}/docs/quickstart.md)\n- [Auth]({host}/docs/auth.md)\n", "text/plain")
        if path == "/docs/":
            if "Claude-User" in ua:
                return self.send(403, "<html><head><title>Just a moment...</title></head><body>cf-chl</body></html>")
            return self.send(200, f"<html><body><main>{LONG_TEXT}</main></body></html>")
        if path == "/docs/quickstart":
            return self.send(200, '<html><body><div id="root"></div><script src="/app.js"></script></body></html>')
        if path == "/docs/limits":
            if "ChatGPT-User" in ua:  # too many requests from this check, every time
                return self.send(429, "<html><body>Too many requests</body></html>")
            return self.send(200, f"<html><body><main>{LONG_TEXT}</main></body></html>")
        if path == "/docs/changelog":
            return self.send(429, "<html><body>Too many requests</body></html>")
        if path == "/docs/quickstart.md":
            if not Site.slowed_down:  # the first request is told to wait, then retried
                Site.slowed_down = True
                return self.send(429, "<html><body>Too many requests</body></html>")
            return self.send(200, "# Quickstart\n\n" + LONG_TEXT, "text/markdown")
        if path == "/docs/auth":
            if "text/markdown" in accept:
                return self.send(200, "# Auth\n\n" + LONG_TEXT, "text/markdown")
            return self.send(200, f"<html><body><main>{LONG_TEXT}</main></body></html>")
        return self.send(404, "<html><body>Not found</body></html>")


class AgentFetchCheckTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.out = os.path.join(tempfile.mkdtemp(), "docs-check.json")
        proc = subprocess.run(
            [sys.executable, "-I", SCRIPT, f"{base}/docs/", "--pages", "5", "--delay", "0.01",
             "--domain", f"http://localhost:{cls.server.server_address[1]}", "--out", cls.out],
            capture_output=True,
            text=True,
            timeout=120,
        )
        cls.stdout = proc.stdout
        assert proc.returncode == 0, proc.stderr
        with open(cls.out, encoding="utf-8") as fh:
            cls.data = json.load(fh)
        cls.base = base

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def page(self, path):
        return next(p for p in self.data["pages"] if p["url"].endswith(path))

    def test_only_docs_pages_are_checked(self):
        urls = [p["url"] for p in self.data["pages"]]
        self.assertEqual(len(urls), 4)
        self.assertFalse(any(u.endswith("/pricing") for u in urls))

    def test_bot_check_blocks_claude_code_but_not_a_browser(self):
        home = self.page("/docs/")["by_profile"]
        self.assertTrue(home["claude-code"]["blocked"])
        self.assertEqual(home["claude-code"]["block_reason"], "Cloudflare challenge")
        self.assertFalse(home["browser"]["blocked"])
        self.assertIn(f"{self.base}/docs/", self.data["summary"]["blocked_for_agents_but_not_browsers"])

    def test_page_with_no_text_without_javascript(self):
        quick = self.page("/docs/quickstart")["by_profile"]
        self.assertTrue(quick["curl"]["js_only_hurts"])
        self.assertFalse(quick["vscode"]["js_only_hurts"])  # VS Code runs JavaScript

    def test_markdown_on_request_and_md_copies(self):
        auth = self.page("/docs/auth")
        self.assertTrue(auth["by_profile"]["claude-code"]["markdown"])
        self.assertFalse(auth["by_profile"]["curl"]["markdown"])
        self.assertTrue(self.page("/docs/quickstart")["markdown_copy"]["ok"])  # after one 429 and a retry
        self.assertFalse(auth["markdown_copy"]["ok"])

    def test_llms_txt_and_broken_links(self):
        s = self.data["summary"]
        self.assertTrue(s["llms_txt"])
        self.assertEqual(s["llms_txt_broken_links"], 1)

    def test_robots_rules(self):
        self.assertIn("ChatGPT-User", self.data["summary"]["robots_blocks"])
        self.assertNotIn("Claude-User", self.data["summary"]["robots_blocks"])

    def test_guessed_paths(self):
        missing = self.data["summary"]["guessed_404"]
        self.assertIn(f"{self.base}/docs/errors", missing)
        self.assertNotIn(f"{self.base}/llms.txt", missing)
        quick_guess = next(g for g in self.data["guessed_paths"] if g["url"].endswith("/docs/getting-started"))
        self.assertEqual(quick_guess["status"], 404)
        self.assertEqual(quick_guess["nearest_page"], f"{self.base}/docs/quickstart")
        auth_guess = next(g for g in self.data["guessed_paths"] if g["url"].endswith("/docs/authentication"))
        self.assertEqual(auth_guess["nearest_page"], f"{self.base}/docs/auth")
        errors_guess = next(g for g in self.data["guessed_paths"] if g["url"].endswith("/docs/errors"))
        self.assertNotIn("nearest_page", errors_guess)  # no errors page to send it to
        # llms.txt exists at the root, so it is not reported as a missed guess.
        self.assertFalse(any(g["url"].endswith("llms.txt") for g in self.data["guessed_paths"]))

    def test_moved_docs_are_followed(self):
        proc = subprocess.run(
            [sys.executable, "-I", SCRIPT, f"{self.base}/old-docs", "--pages", "2", "--delay", "0.01"],
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn(f"Docs: {self.base}/docs/", proc.stdout)
        self.assertIn("redirects here", proc.stdout)

    def test_agents_md_on_the_main_domain(self):
        found = self.data["summary"]["agents_md"]
        self.assertEqual(found, [f"http://localhost:{self.server.server_address[1]}/AGENTS.md"])
        docs_entry = next(e for e in self.data["agents_md"] if e["url"] == f"{self.base}/AGENTS.md")
        self.assertFalse(docs_entry["ok"])
        self.assertIn("AGENTS.md: yes", self.stdout)

    def test_no_main_domain_means_docs_roots_only(self):
        proc = subprocess.run(
            [sys.executable, "-I", SCRIPT, f"{self.base}/docs/", "--pages", "1", "--delay", "0.01"],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("AGENTS.md: no", proc.stdout)

    def test_rate_limited_is_not_blocked_or_missing(self):
        limits = self.page("/docs/limits")["by_profile"]
        self.assertTrue(limits["chatgpt-user"]["rate_limited"])
        self.assertFalse(limits["chatgpt-user"]["blocked"])
        self.assertFalse(limits["curl"]["rate_limited"])
        row = self.data["summary"]["by_profile"]["chatgpt-user"]
        self.assertEqual(row["rate_limited"], [f"{self.base}/docs/limits"])
        self.assertNotIn(f"{self.base}/docs/limits", [e["url"] for e in row["errors"]])
        self.assertNotIn(f"{self.base}/docs/limits", self.data["summary"]["blocked_for_agents_but_not_browsers"])
        # A guessed path that stayed 429 wasn't checked, so it isn't reported as a 404.
        self.assertIn(f"{self.base}/docs/changelog", self.data["summary"]["guessed_not_checked"])
        self.assertNotIn(f"{self.base}/docs/changelog", self.data["summary"]["guessed_404"])
        self.assertGreaterEqual(self.data["summary"]["rate_limited"], 2)
        self.assertIn("Rate limited (HTTP 429)", self.stdout)

    def test_report_prints(self):
        self.assertIn("Blocked for agents but not for a browser", self.stdout)
        self.assertIn("Paths agents often try that return 404", self.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
