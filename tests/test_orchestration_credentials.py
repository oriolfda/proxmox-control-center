import unittest
from tempfile import TemporaryDirectory

from app.credential_store import set_credential
from app.orchestration.credentials import (
    resolve_orchestrator_token, OrchestratorCredentialError,
)


class OrchestratorCredentialsTests(unittest.TestCase):
    def test_resolves_existing_store_token(self):
        with TemporaryDirectory() as root:
            ref = "credential:orchestrator/default"
            set_credential(ref, {"token": "x" * 48}, kind="bearer", root=root)
            self.assertEqual(resolve_orchestrator_token(ref, root=root), "x" * 48)

    def test_rejects_other_provider(self):
        with self.assertRaises(OrchestratorCredentialError):
            resolve_orchestrator_token("credential:projects/default")

    def test_rejects_unexpected_secret_fields(self):
        with TemporaryDirectory() as root:
            ref = "credential:orchestrator/default"
            set_credential(ref, {"token": "x" * 48, "extra": "bad"}, kind="bearer", root=root)
            with self.assertRaises(OrchestratorCredentialError):
                resolve_orchestrator_token(ref, root=root)


if __name__ == "__main__":
    unittest.main()
