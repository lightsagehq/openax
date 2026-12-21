import io
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "skills" / "openax" / "scripts"))

import check_links  # noqa: E402
import openapi_summary  # noqa: E402

SPEC = {
    "openapi": "3.1.0",
    "info": {"title": "Lumen API", "version": "2026-01-01"},
    "servers": [{"url": "https://api.lumen.test/v1"}],
    "components": {
        "securitySchemes": {"bearer": {"type": "http", "scheme": "bearer"}},
        "schemas": {
            "Error": {
                "type": "object",
                "properties": {"error": {"type": "object", "properties": {"code": {}, "message": {}}}},
            }
        },
        "responses": {
            "Unauthorized": {
                "description": "Missing or bad key",
                "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Error"}}},
            }
        },
    },
    "paths": {
        "/users": {
            "get": {
                "operationId": "listUsers",
                "summary": "List users",
                "tags": ["Users"],
                "responses": {"200": {"description": "ok"}, "401": {"$ref": "#/components/responses/Unauthorized"}},
            }
        }
    },
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path == "/ok" else 404)
        self.end_headers()

    def log_message(self, *args):
        pass


class OpenApiSummaryTest(unittest.TestCase):
    def test_summary(self):
        data = openapi_summary.summarize(SPEC, 10)
        self.assertEqual(data["servers"], ["https://api.lumen.test/v1"])
        self.assertEqual(data["auth"][0]["scheme"], "bearer")
        self.assertEqual(data["errors"]["401"]["body_fields"], ["error{code, message}"])
        self.assertEqual(data["operations"][0]["id"], "listUsers")

    def test_swagger_2(self):
        spec = {
            "swagger": "2.0",
            "info": {"title": "Old API", "version": "1"},
            "host": "api.old.test",
            "basePath": "/v1",
            "securityDefinitions": {"key": {"type": "apiKey", "in": "header", "name": "X-Api-Key"}},
            "paths": {},
        }
        data = openapi_summary.summarize(spec, 10)
        self.assertEqual(data["servers"], ["https://api.old.test/v1"])
        self.assertEqual(data["auth"][0]["header_or_param"], "X-Api-Key")


class CheckLinksTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_reports_broken_and_skips_placeholders(self):
        text = (
            f"[ok]({self.base}/ok) and [gone]({self.base}/gone).\n"
            f"Template: {self.base}/users/{{id}} and <{self.base}/ok>\n"
        )
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as fh:
            fh.write(text)
        out = io.StringIO()
        with redirect_stdout(out):
            code = check_links.main([fh.name])
        self.assertEqual(code, 1)
        self.assertIn("2 URLs checked, 1 broken", out.getvalue())
        self.assertIn("404", out.getvalue())

    def run_on(self, text):
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as fh:
            fh.write(text)
        out = io.StringIO()
        with redirect_stdout(out):
            code = check_links.main([fh.name])
        return code, out.getvalue()

    def test_unreachable_host(self):
        code, out = self.run_on("[down](http://127.0.0.1:1/x)\n")
        self.assertEqual(code, 1)
        self.assertIn("error  http://127.0.0.1:1/x", out)


if __name__ == "__main__":
    unittest.main()
