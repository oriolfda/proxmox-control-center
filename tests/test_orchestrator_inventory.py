import json
import os
import tempfile
import unittest

from app.orchestrator_inventory import read_inventory


class OrchestratorInventoryTests(unittest.TestCase):
    def test_missing_registry(self):
        self.assertEqual(read_inventory("/nonexistent/pcc-orchestrators.json")["status"], "not_configured")

    def test_redacted_and_disabled(self):
        row = {"id": "o01", "adapter_kind": "native-v1",
               "endpoint": "https://orchestrator.example.internal:8443",
               "credential_ref": "credential:orchestrator/o01",
               "enabled": False}
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "registry.json")
            with open(path, "w", encoding="utf-8") as handle:
                json.dump({"schema_version": 1, "orchestrators": [row]}, handle)
            result = read_inventory(path)
        self.assertEqual(result["items"][0]["status"], "disabled")
        self.assertNotIn("credential_ref", str(result))
        self.assertEqual(result["items"][0]["actions_available"], [])

    def test_invalid_registry_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "registry.json")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write('{"schema_version":1,"orchestrators":[{"id":"bad"}]}')
            result = read_inventory(path)
        self.assertEqual(result["status"], "invalid_configuration")
        self.assertEqual(result["items"], [])


if __name__ == "__main__":
    unittest.main()
