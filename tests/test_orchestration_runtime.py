"""Read-only native API regression tests; no sockets or external services."""
import io
import json
import unittest
from types import SimpleNamespace

from app.orchestration.runtime import make_app


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        settings = SimpleNamespace(orchestrator_id="default")
        self.token = "test-token-" + "x" * 40
        self.app = make_app(settings, {"schema_version": 1, "bindings": []}, self.token)

    def request(self, path, method="GET", token=None):
        result = {}
        def start(status, headers):
            result["status"] = status
            result["headers"] = dict(headers)
        body = b"".join(self.app({
            "REQUEST_METHOD": method, "PATH_INFO": path,
            "HTTP_AUTHORIZATION": "Bearer " + (token if token is not None else self.token),
            "wsgi.input": io.BytesIO(b""),
        }, start))
        return result["status"], json.loads(body), result["headers"]

    def test_native_routes(self):
        for route in ("/v1/health", "/v1/capabilities", "/v1/projects"):
            with self.subTest(route=route):
                status, body, headers = self.request(route)
                self.assertEqual(status, "200 OK")
                self.assertEqual(headers["Cache-Control"], "no-store")
                self.assertIsInstance(body, dict)

    def test_unauthorized(self):
        status, _, _ = self.request("/v1/projects", token="wrong")
        self.assertEqual(status, "401 Unauthorized")

    def test_no_mutation_routes(self):
        status, _, _ = self.request("/v1/projects", method="POST")
        self.assertEqual(status, "405 Method Not Allowed")
        status, _, _ = self.request("/v1/deploy")
        self.assertEqual(status, "404 Not Found")


if __name__ == "__main__":
    unittest.main()
