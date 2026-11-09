import unittest
from app.orchestration.registry import parse_registry, OrchestratorRegistryError

ENTRY = {
    "id": "o01", "adapter_kind": "native-v1",
    "endpoint": "https://orchestrator.example:8788",
    "credential_ref": "credential:orchestrator/o01", "enabled": False,
}


class OrchestratorRegistryTests(unittest.TestCase):
    def parse(self, entries):
        return parse_registry({"schema_version": 1, "orchestrators": entries})

    def test_valid_and_no_secret_reference_in_public_view(self):
        registry = self.parse([ENTRY])
        public = registry.public_inventory()
        self.assertEqual(public[0]["status"], "disabled")
        self.assertNotIn("credential_ref", public[0])
        self.assertEqual(public[0]["actions_available"], [])

    def test_reject_duplicates(self):
        with self.assertRaises(OrchestratorRegistryError):
            self.parse([ENTRY, ENTRY])

    def test_reject_embedded_credentials(self):
        with self.assertRaises(OrchestratorRegistryError):
            self.parse([dict(ENTRY, endpoint="https://user:password@host.example:8788")])

    def test_reject_wrong_credential_provider(self):
        with self.assertRaises(OrchestratorRegistryError):
            self.parse([dict(ENTRY, credential_ref="credential:projects/o01")])

    def test_reject_http(self):
        with self.assertRaises(OrchestratorRegistryError):
            self.parse([dict(ENTRY, endpoint="http://host.example:8788")])

    def test_reject_bool_schema_version(self):
        with self.assertRaises(OrchestratorRegistryError):
            parse_registry({"schema_version": True, "orchestrators": []})

    def test_reject_invalid_enabled_type(self):
        with self.assertRaises(OrchestratorRegistryError):
            self.parse([dict(ENTRY, enabled=1)])


if __name__ == "__main__":
    unittest.main()
