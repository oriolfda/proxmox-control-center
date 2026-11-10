import json
import unittest
from unittest.mock import Mock, patch

from app.orchestration.registry import RegisteredOrchestrator
from app.orchestration.simulation_probe import probe_rejected_plan
from app.orchestration.discovery import SecureDiscoveryError


class SimulationProbeTests(unittest.TestCase):
    def setUp(self):
        self.entry = RegisteredOrchestrator(
            "default", "https://default-orchestrator:8789",
            "credential:orchestrator/default", True,
        )

    @patch("app.orchestration.simulation_probe.resolve_orchestrator_token",
           return_value="x" * 48)
    def test_rejected_unknown_project_is_successful_probe(self, _):
        response = Mock(status=400)
        response.getheader.return_value = "application/json"
        response.read.return_value = b'{"error":"invalid_plan_request"}'
        conn = Mock()
        conn.getresponse.return_value = response
        factory = Mock(return_value=conn)
        result = probe_rejected_plan(self.entry, connection_factory=factory)
        self.assertTrue(result["unregistered_project_rejected"])
        self.assertFalse(result["authorized_plan_verified"])
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(conn.request.call_args.args[:2], ("POST", "/v1/plan"))
        payload = json.loads(conn.request.call_args.kwargs["body"])
        self.assertEqual(payload["project_id"], "pcc-probe-unregistered")
        self.assertEqual(payload["action"], "prepare")
        self.assertTrue(factory.call_args.kwargs["context"].check_hostname)
        conn.close.assert_called_once()

    @patch("app.orchestration.simulation_probe.resolve_orchestrator_token",
           return_value="x" * 48)
    def test_success_response_fails_closed(self, _):
        response = Mock(status=200)
        conn = Mock()
        conn.getresponse.return_value = response
        with self.assertRaises(SecureDiscoveryError):
            probe_rejected_plan(self.entry, connection_factory=Mock(return_value=conn))

    @patch("app.orchestration.simulation_probe.resolve_orchestrator_token")
    def test_disabled_never_resolves_credentials(self, resolver):
        entry = RegisteredOrchestrator(
            "default", "https://default-orchestrator:8789",
            "credential:orchestrator/default", False,
        )
        with self.assertRaises(SecureDiscoveryError):
            probe_rejected_plan(entry)
        resolver.assert_not_called()


if __name__ == "__main__":
    unittest.main()
