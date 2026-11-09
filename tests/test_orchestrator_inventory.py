import json
import os
import tempfile
import unittest

from app.orchestrator_inventory import read_inventory, read_settings_inventory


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


    def test_existing_projects_provider_is_read_only_and_redacted(self):
        class Site:
            def provider_config(self, name):
                self.name = name
                return {"endpoint": "https://example.internal/api/projects",
                        "token": "must-not-leak", "ca_file": "/secret/ca.pem"}
        result = read_settings_inventory(Site(), "/nonexistent/pcc-orchestrators.json")
        self.assertEqual(result["items"][0]["id"], "projects-provider")
        self.assertEqual(result["items"][0]["adapter_kind"], "existing-projects")
        self.assertEqual(result["items"][0]["status"], "configured_not_verified")
        self.assertEqual(result["items"][0]["actions_available"], [])
        self.assertNotIn("must-not-leak", str(result))
        self.assertNotIn("ca_file", str(result))

    def test_missing_provider_remains_unconfigured(self):
        class Site:
            def provider_config(self, name):
                return {}
        result = read_settings_inventory(Site(), "/nonexistent/pcc-orchestrators.json")
        self.assertEqual(result["items"], [])
        self.assertEqual(result["status"], "not_configured")

    def test_provider_with_embedded_credentials_not_displayed(self):
        class Site:
            def provider_config(self, name):
                return {"endpoint": "https://user:pass@example.internal/api/projects"}
        result = read_settings_inventory(Site(), "/nonexistent/pcc-orchestrators.json")
        self.assertEqual(result["items"], [])


if __name__ == "__main__":
    unittest.main()
