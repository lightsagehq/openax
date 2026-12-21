"""Edge cases found on real sites. Run from the repo root:
python3 -I -m unittest discover -s tests/scripts
"""

from __future__ import annotations

import gzip
import os
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "skills", "openax", "scripts"))

import agent_fetch_check as afc  # noqa: E402

LONG_TEXT = " ".join(["Install the SDK and call the API with your key."] * 30)
PROFILE = afc.PROFILE_BY_ID["curl"]


def response(status, body="", url="https://example.com/docs/a", final_url=None, ctype="text/html"):
    return afc._Response(url, status, final_url or url, ctype, body)


class AnalyzeTest(unittest.TestCase):
    def test_failed_request_counts_as_blocked(self):
        out = afc.analyze(afc._Response("https://x.test/", None, "https://x.test/", "", "", "URLError"), PROFILE)
        self.assertTrue(out["blocked"])
        self.assertEqual(out["block_reason"], "request failed")
        self.assertFalse(out["js_only_hurts"])  # summary reads this for every result

    def test_redirect_to_login_counts_as_blocked(self):
        body = f"<html><body><main>{LONG_TEXT}</main></body></html>"
        out = afc.analyze(response(200, body, final_url="https://example.com/login?next=/docs/a"), PROFILE)
        self.assertTrue(out["blocked"])
        self.assertEqual(out["block_reason"], "redirected to a login page")


class NearestPageTest(unittest.TestCase):
    def test_synonym_wins_and_deep_pages_are_skipped(self):
        # A similar-looking page once won over the real one (/authentication -> /introduction).
        paths = ["/docs/introduction", "/docs/auth", "/docs/guides/payments/auth"]
        self.assertEqual(afc.nearest_page("/docs/authentication", paths, "/docs"), "/docs/auth")
        self.assertIsNone(afc.nearest_page("/docs/authentication", ["/docs/a/b/auth"], "/docs"))


class Site(BaseHTTPRequestHandler):
    """/locked/* blocks everyone; /open/* is gzip-compressed; the sitemap is an index."""

    def log_message(self, *args):
        pass

    def send(self, status, body, ctype="text/html; charset=utf-8", compress=False):
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        if compress:
            data = gzip.compress(data)
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        host = f"http://{self.headers['Host']}"
        path = self.path.split("?")[0]
        if path == "/sitemap.xml":
            return self.send(
                200,
                f'<?xml version="1.0"?><sitemapindex><sitemap><loc>{host}/maps/pages.xml</loc></sitemap></sitemapindex>',
                "application/xml",
            )
        if path == "/maps/pages.xml":
            pages = ("/locked/", "/locked/a", "/locked/b", "/open/x/page", "/open/y", "/open/z")
            locs = "".join(f"<url><loc>{host}{p}</loc></url>" for p in pages)
            return self.send(200, f'<?xml version="1.0"?><urlset>{locs}</urlset>', "application/xml")
        if path.startswith("/locked"):
            return self.send(403, "<html><head><title>Just a moment...</title></head><body>cf-chl</body></html>")
        if path.startswith("/open/") and not path.endswith(".md"):
            return self.send(200, f"<html><body><main>{LONG_TEXT}</main></body></html>", compress=True)
        return self.send(404, "<html><body>Not found</body></html>")


class SiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_blocked_for_every_profile(self):
        data = afc.check(f"{self.base}/locked/", 3)
        self.assertEqual(data["discovery"]["method"], "sitemap")  # found through the sitemap index
        self.assertEqual(len(data["summary"]["blocked_for_every_profile"]), 3)
        self.assertEqual(data["summary"]["blocked_for_agents_but_not_browsers"], [])

    def test_one_page_url_widens_to_its_docs_folder(self):
        data = afc.check(f"{self.base}/open/x/page", 5)
        self.assertEqual(data["discovery"]["docs_pages_found"], 3)
        urls = [p["url"] for p in data["pages"]]
        self.assertIn(f"{self.base}/open/y", urls)
        page = data["pages"][0]["by_profile"]["claude-code"]
        self.assertEqual(page["status"], 200)
        self.assertGreater(page["words"], 80)  # gzip body decoded


if __name__ == "__main__":
    unittest.main()
