from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
import threading
import unittest
from http.client import IncompleteRead
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock
from urllib import error

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "skills", "openax", "scripts")
sys.path.insert(0, SCRIPTS)

import connect  # noqa: E402

EXAMPLE = os.path.join(SCRIPTS, "..", "schema", "example.bundle.json")


class Api(BaseHTTPRequestHandler):
    live = True
    refuse = False
    polls = 0

    def log_message(self, *args):
        pass

    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        if not Api.live:
            return self.reply(404, {"detail": "Not Found"})
        if Api.refuse:
            return self.reply(400, {"detail": {"message": "x", "errors": [
                {"field": "evals[0].covers", "message": "not a path"}]}})
        self.reply(200, {"connect_url": "https://app.test/connect?code=ABCD-1234", "user_code": "ABCD-1234",
                         "poll_token": "tok", "interval": 0, "expires_in": 30})

    def do_GET(self):
        Api.polls += 1
        if Api.polls < 2:
            return self.reply(200, {"status": "pending"})
        self.reply(200, {"status": "approved", "api_key": "secret-key", "app_url": "https://app.test/o/1",
                         "mcp_url": "https://mcp.test/mcp"})


class ConnectTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Api)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.api = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        cwd = os.getcwd()
        os.chdir(self.tmp.name)
        self.addCleanup(os.chdir, cwd)

    def test_falls_back_to_upload_when_connect_is_not_live(self):
        Api.live = False
        result = connect.start(EXAMPLE, self.api)
        self.assertEqual(result["mode"], "upload")
        self.assertEqual(result["url"], "https://app.lightsage.com/welcome/openax?domain=lumen.dev&utm_source=openax"
                                        "&utm_medium=skill&utm_campaign=openax&utm_content=import_link")

    def test_the_connect_link_carries_the_utms_and_keeps_its_code(self):
        Api.live = True
        result = connect.start(EXAMPLE, self.api)
        self.assertEqual(result["connect_url"], "https://app.test/connect?code=ABCD-1234&utm_source=openax"
                                                "&utm_medium=skill&utm_campaign=openax&utm_content=connect_code")

    def test_utms_replace_old_ones_and_keep_everything_else(self):
        url = connect.with_utm("https://app.test/welcome/openax?code=AB%2BC-12&utm_content=x&empty=#top", "connect_code")
        self.assertEqual(url, "https://app.test/welcome/openax?code=AB%2BC-12&empty=&utm_source=openax"
                              "&utm_medium=skill&utm_campaign=openax&utm_content=connect_code#top")
        self.assertEqual(connect.upload_url("a b.dev"), connect.with_utm(
            "https://app.lightsage.com/welcome/openax?domain=a+b.dev", "import_link"))

    def test_a_refused_bundle_says_what_to_fix(self):
        Api.live = Api.refuse = True
        self.addCleanup(setattr, Api, "refuse", False)
        self.assertEqual(connect.start(EXAMPLE, self.api),
                         {"status": "invalid", "problems": ["evals[0].covers: not a path"]})

    def test_approval_saves_the_key_without_printing_it(self):
        Api.live, Api.polls = True, 0
        self.assertEqual(connect.start(EXAMPLE, self.api)["user_code"], "ABCD-1234")
        with mock.patch.dict(os.environ, {"HOME": self.tmp.name}):
            result = connect.wait(timeout=10)
            key_file = os.path.expanduser(connect.KEY_PATH)
            with open(key_file, encoding="utf-8") as fh:
                self.assertEqual(fh.read().strip(), "secret-key")
            self.assertEqual(stat.S_IMODE(os.stat(key_file).st_mode), 0o600)
        self.assertEqual(result["status"], "approved")
        self.assertNotIn("secret-key", json.dumps(result))
        self.assertFalse(os.path.exists(connect.STATE))

    def test_a_private_file_is_never_readable_by_others(self):
        old_umask = os.umask(0)
        self.addCleanup(os.umask, old_umask)
        with mock.patch.object(os, "chmod"):  # the mode it is created with, before any chmod
            connect._write_private("new", "secret")
        self.assertEqual(stat.S_IMODE(os.stat("new").st_mode), 0o600)
        with open("old", "w", encoding="utf-8") as fh:
            fh.write("a longer earlier key")
        os.chmod("old", 0o644)
        connect._write_private("old", "secret")
        self.assertEqual(stat.S_IMODE(os.stat("old").st_mode), 0o600)
        with open("old", encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "secret")

    def test_a_failed_poll_does_not_end_the_wait(self):
        Api.live, Api.polls = True, 0
        connect.start(EXAMPLE, self.api)
        real, failures = connect._call, [TimeoutError("timed out"), error.URLError("no route"),
                                         IncompleteRead(b""), json.JSONDecodeError("bad", "", 0)]

        def flaky(*args):
            if failures:
                raise failures.pop()
            return real(*args)

        with mock.patch.dict(os.environ, {"HOME": self.tmp.name}), mock.patch.object(connect, "_call", flaky):
            result = connect.wait(timeout=10)
        self.assertEqual(failures, [])
        self.assertEqual(result["status"], "approved")

    def test_a_key_lost_on_the_way_is_said_not_crashed_on(self):
        Api.live = True
        connect.start(EXAMPLE, self.api)
        reply = (200, {"status": "approved", "app_url": "https://app.test/o/1"})
        with mock.patch.dict(os.environ, {"HOME": self.tmp.name}), \
                mock.patch.object(connect, "_call", return_value=reply):
            result = connect.wait(timeout=10)
            self.assertFalse(os.path.exists(os.path.expanduser(connect.KEY_PATH)))
        self.assertEqual((result["status"], result["key_file"]), ("approved", None))
        self.assertIn("API key didn't arrive", result["message"])
        self.assertFalse(os.path.exists(connect.STATE))


if __name__ == "__main__":
    unittest.main()
