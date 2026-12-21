"""find_questions.py: what each search keeps, and what happens when one fails."""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from email.message import Message
from unittest import mock
from urllib import error, parse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "skills", "openax", "scripts"))

import find_questions as fq  # noqa: E402


def issue(n, association="NONE", kind="User"):
    return {"html_url": f"https://github.com/lumen/lumen-js/issues/{n}", "title": f"Problem {n}", "comments": n,
            "created_at": "2026-05-01T00:00:00Z", "body": "It <b>fails</b>\n\nhere", "author_association": association, "user": {"type": kind}}


GITHUB = {"items": [issue(9), issue(8, "MEMBER"), issue(7, "CONTRIBUTOR"), issue(6, kind="Bot"), issue(5)]}
STACK = {"items": [
    {"title": "Lumen &amp; Next.js", "link": "https://stackoverflow.com/questions/1/x", "tags": ["lumen"], "body": "", "answer_count": 2, "creation_date": 1760000000},
    {"title": "A lumen of light", "link": "https://stackoverflow.com/questions/2/x", "tags": ["physics"], "body": "bright", "creation_date": 1760000000}]}
EXA_TEXT = ("Title: Lumen webhook help\nURL: https://www.reddit.com/r/webdev/comments/abc/x\nPublished: N/A\nHighlights:\nLumen drops it\n\n"
            "Title: Lumen pricing\nURL: https://lumen.dev/pricing\nHighlights:\nLumen costs\n\n"
            "Title: Other tool\nURL: https://github.com/x/y/issues/3\nHighlights:\nnothing here\n")


def exa_reply(text, bad=False):
    return "event: message\ndata: " + json.dumps({"result": {"isError": bad, "content": [{"type": "text", "text": text}]}}) + "\n\n"


class Response(io.BytesIO):
    pass


def limit(code=403, **headers):
    msg = Message()
    for k, v in headers.items():
        msg[k.replace("_", "-")] = v
    return error.HTTPError("https://api.github.com", code, "limited", msg, io.BytesIO())


class FindQuestionsTest(unittest.TestCase):
    def setUp(self):
        fq.waited = 0.0
        self.out = os.path.join(tempfile.mkdtemp(), "setup", "questions.json")
        self.requests = []
        self.replies = {"api.github.com": [json.dumps(GITHUB)], "api.stackexchange.com": [json.dumps(STACK)], "mcp.exa.ai": [exa_reply(EXA_TEXT)]}
        self.slept = []
        for patch in (mock.patch.object(fq.request, "urlopen", self.urlopen), mock.patch.object(fq.time, "sleep", self.slept.append),
                      mock.patch.object(fq, "github_token", lambda: "gh-secret"), mock.patch.dict(os.environ, {"EXA_API_KEY": "exa-secret"})):
            patch.start()
            self.addCleanup(patch.stop)

    def urlopen(self, req, timeout):
        self.requests.append(req)
        replies = self.replies[parse.urlparse(req.full_url).netloc]
        reply = replies.pop(0) if len(replies) > 1 else replies[0]
        if isinstance(reply, Exception):
            raise reply
        return Response(reply.encode())

    def run_it(self, *extra, surface="sdk", repo=("--repo", "lumen/lumen-js")):
        self.printed = io.StringIO()
        with contextlib.redirect_stdout(self.printed), contextlib.redirect_stderr(io.StringIO()):
            code = fq.main(["--surface", surface, "--product", "Lumen", "--domain", "lumen.dev", "--out", self.out, *repo, *extra])
        with open(self.out, encoding="utf-8") as fh:
            return code, json.load(fh)

    def test_keeps_threads_from_outside_the_company_about_the_product(self):
        code, data = self.run_it()
        self.assertEqual(code, 0)
        self.assertEqual({t["url"]: t["kind"] for t in data["threads"]}, {
            "https://github.com/lumen/lumen-js/issues/9": "issue", "https://github.com/lumen/lumen-js/issues/5": "issue",
            "https://stackoverflow.com/questions/1/x": "forum", "https://www.reddit.com/r/webdev/comments/abc/x": "forum"})
        self.assertEqual((data["threads"][0]["excerpt"], data["threads"][2]["title"]), ("It fails here", "Lumen & Next.js"))
        self.assertEqual({n: s["status"] for n, s in data["searches"]["sdk"].items()}, {"github": "ok", "stackoverflow": "ok", "exa": "ok"})

    def test_each_key_goes_only_to_its_own_service_and_is_never_saved(self):
        _, data = self.run_it("--topic", "webhooks")
        for req in self.requests:
            host, sent = parse.urlparse(req.full_url).netloc, str(req.header_items()) + str(req.data) + req.full_url
            self.assertEqual("gh-secret" in sent, host == "api.github.com")
            self.assertEqual("exa-secret" in sent, host == "mcp.exa.ai")
            if host == "api.github.com":
                self.assertIn("is%3Apublic", req.full_url)
        self.assertNotIn("secret", json.dumps(data) + self.printed.getvalue())

    def test_waits_at_the_github_limit_then_gives_up(self):
        self.replies["api.github.com"] = [limit(Retry_After="20"), json.dumps(GITHUB)]
        _, data = self.run_it()
        self.assertEqual((self.slept, data["searches"]["sdk"]["github"]["status"]), ([20.0], "ok"))
        fq.waited = 0.0
        self.replies["api.github.com"] = [limit(Retry_After="500")]
        _, data = self.run_it(surface="cli")
        self.assertEqual(data["searches"]["cli"]["github"], {"status": "failed", "why": "rate limited"})
        self.assertEqual(self.slept, [20.0])

    def test_an_expired_login_searches_without_it(self):
        self.replies["api.github.com"] = [limit(401), json.dumps(GITHUB)]
        _, data = self.run_it()
        self.assertEqual(data["searches"]["sdk"]["github"]["status"], "ok")
        github = [r for r in self.requests if "api.github.com" in r.full_url]
        self.assertEqual([r.has_header("Authorization") for r in github], [True, False])

    def test_a_refused_exa_search_is_a_failed_one(self):
        for reply in (exa_reply("You've hit Exa's free MCP rate limit."), exa_reply("nope", bad=True), "<html>", limit(429)):
            self.replies["mcp.exa.ai"] = [reply]
            _, data = self.run_it(surface="mcp")
            self.assertEqual(data["searches"]["mcp"]["exa"]["status"], "failed")
        self.assertEqual(self.slept, [])

    def test_a_later_run_adds_and_a_failure_keeps_the_earlier_result(self):
        self.run_it()
        for host in self.replies:
            self.replies[host] = [limit(500)]
        code, data = self.run_it()
        self.assertEqual((code, len(data["threads"]), data["searches"]["sdk"]["github"]["status"]), (1, 4, "ok"))
        self.replies["api.github.com"] = [json.dumps(GITHUB)]
        _, data = self.run_it(surface="docs")
        self.assertEqual((len(data["threads"]), data["threads"][0]["surfaces"]), (4, ["sdk", "docs"]))

    def test_a_product_with_no_public_repo(self):
        _, data = self.run_it(repo=("--no-repo",))
        self.assertEqual(data["searches"]["sdk"]["github"], {"status": "skipped", "why": "no public repo"})
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            self.run_it(repo=("--repo", "lumen/js is:private"))


if __name__ == "__main__":
    unittest.main()
