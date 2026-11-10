"""Simulation endpoint tests: no sockets, no Docker, no SSH."""
import io
import json
import unittest
from types import SimpleNamespace

from app.orchestration.runtime import make_app


class PlanApiTests(unittest.TestCase):
    def setUp(self):
        self.token = "x" * 48
        settings = SimpleNamespace(
            orchestrator_id="default",
            targets=[SimpleNamespace(id="lab-target", actions=frozenset({"prepare", "deploy"}))],
        )
        inventory = {"schema_version": 1, "bindings": [{
            "project_id": "lab", "environment_id": "qa",
            "target_id": "lab-target", "repository_url": "https://example.invalid/lab.git",
            "branch": "qa", "allowed_actions": ["prepare", "deploy"],
        }]}
        self.app = make_app(settings, inventory, self.token)

    def request(self, payload, *, token=None, method="POST", content_type="application/json"):
        body = json.dumps(payload).encode("utf-8")
        status = {}
        def start(value, headers):
            status["value"] = value
            status["headers"] = dict(headers)
        result = self.app({
            "REQUEST_METHOD": method, "PATH_INFO": "/v1/plan",
            "HTTP_AUTHORIZATION": "Bearer " + (self.token if token is None else token),
            "CONTENT_TYPE": content_type, "CONTENT_LENGTH": str(len(body)),
            "wsgi.input": io.BytesIO(body),
        }, start)
        return status["value"], json.loads(b"".join(result)), status["headers"]

    def test_authorized_prepare_simulation(self):
        status, result, headers = self.request({
            "project_id": "lab", "environment_id": "qa",
            "action": "prepare", "expected_commit": None,
        })
        self.assertEqual(status, "200 OK")
        self.assertEqual(result["mode"], "simulation")
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(result["target_id"], "lab-target")
        self.assertTrue(result["plan_id"].startswith("plan-"))
        self.assertEqual(headers["Cache-Control"], "no-store")

    def test_deploy_plan_requires_commit(self):
        payload = {"project_id": "lab", "environment_id": "qa",
                   "action": "deploy", "expected_commit": None}
        self.assertEqual(self.request(payload)[0], "400 Bad Request")
        payload["expected_commit"] = "a" * 40
        self.assertEqual(self.request(payload)[0], "200 OK")

    def test_unknown_project_denied(self):
        status, _, _ = self.request({
            "project_id": "unknown", "environment_id": "qa",
            "action": "prepare", "expected_commit": None,
        })
        self.assertEqual(status, "400 Bad Request")

    def test_unapproved_action_denied(self):
        status, _, _ = self.request({
            "project_id": "lab", "environment_id": "qa",
            "action": "approve", "expected_commit": "a" * 40,
        })
        self.assertEqual(status, "400 Bad Request")

    def test_unauthenticated_denied(self):
        status, result, _ = self.request({
            "project_id": "lab", "environment_id": "qa",
            "action": "prepare", "expected_commit": None,
        }, token="wrong")
        self.assertEqual(status, "401 Unauthorized")
        self.assertEqual(result["error"], "unauthorized")

    def test_get_plan_denied(self):
        self.assertEqual(self.request({}, method="GET")[0], "405 Method Not Allowed")

    def test_unknown_fields_denied(self):
        status, _, _ = self.request({
            "project_id": "lab", "environment_id": "qa",
            "action": "prepare", "expected_commit": None,
            "execute": True,
        })
        self.assertEqual(status, "400 Bad Request")

    def test_invalid_media_type_denied(self):
        self.assertEqual(self.request({}, content_type="text/plain")[0],
                         "415 Unsupported Media Type")


if __name__ == "__main__":
    unittest.main()
