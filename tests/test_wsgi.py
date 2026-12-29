"""Smoke tests for the Vercel WSGI adapter."""

import io
import json
import os
import tempfile
import unittest

from helpdesk.wsgi import make_wsgi_app


def call(app, method, path, body=b"", content_type="application/x-www-form-urlencoded"):
    status = {}

    def start_response(s, headers):
        status["s"] = s
        status["h"] = dict(headers)

    environ = {
        "REQUEST_METHOD": method,
        "PATH_INFO": path,
        "QUERY_STRING": "",
        "CONTENT_LENGTH": str(len(body)),
        "CONTENT_TYPE": content_type,
        "wsgi.input": io.BytesIO(body),
    }
    payload = b"".join(app(environ, start_response))
    return status["s"], status["h"], payload


class TestWsgi(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        os.unlink(self.db)
        self.app = make_wsgi_app(self.db)

    def tearDown(self):
        if os.path.exists(self.db):
            os.unlink(self.db)

    def test_dashboard_seeded(self):
        status, _, body = call(self.app, "GET", "/")
        self.assertTrue(status.startswith("200"))
        self.assertIn(b"[Demo]", body)

    def test_api_stats_and_create(self):
        status, _, body = call(self.app, "GET", "/api/stats")
        self.assertTrue(status.startswith("200"))
        self.assertGreater(json.loads(body)["total"], 0)
        status, _, body = call(
            self.app, "POST", "/api/tickets",
            json.dumps({"title": "Smoke test", "requester": "Test",
                        "priority": "Low", "category": "Other"}).encode(),
            "application/json")
        self.assertTrue(status.startswith("201"), body)

    def test_healthz_and_404(self):
        self.assertTrue(call(self.app, "GET", "/healthz")[0].startswith("200"))
        self.assertTrue(call(self.app, "GET", "/nope")[0].startswith("404"))


if __name__ == "__main__":
    unittest.main()
