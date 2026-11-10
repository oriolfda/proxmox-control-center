import unittest
from unittest.mock import patch

from app.orchestration.pcc_discovery import inspect_with_pcc_credentials
from app.orchestration.registry import RegisteredOrchestrator


class PccDiscoveryIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.entry = RegisteredOrchestrator(
            "default", "https://default-orchestrator:8789",
            "credential:orchestrator/default", True
        )

    @patch("app.orchestration.pcc_discovery.inspect_registered")
    @patch("app.orchestration.pcc_discovery.resolve_orchestrator_token")
    def test_uses_pcc_store_and_existing_verified_discovery(self, resolve, inspect):
        resolve.return_value = "x" * 48
        inspect.return_value = {"orchestrator_id": "default"}
        result = inspect_with_pcc_credentials(self.entry, credential_root="/tmp/test-secrets")
        self.assertEqual(result["orchestrator_id"], "default")
        passed = inspect.call_args
        self.assertIs(passed.args[0], self.entry)
        self.assertEqual(
            passed.kwargs["resolve_secret"](self.entry.credential_ref),
            "x" * 48
        )
        resolve.assert_called_once_with(
            self.entry.credential_ref, root="/tmp/test-secrets"
        )

    @patch("app.orchestration.pcc_discovery.inspect_registered")
    def test_disabled_never_connects(self, inspect):
        entry = RegisteredOrchestrator(
            self.entry.id, self.entry.endpoint, self.entry.credential_ref, False
        )
        with self.assertRaises(ValueError):
            inspect_with_pcc_credentials(entry)
        inspect.assert_not_called()

    def test_rejects_unregistered_object(self):
        with self.assertRaises(TypeError):
            inspect_with_pcc_credentials(object())


if __name__ == "__main__":
    unittest.main()
