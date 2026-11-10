import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app.orchestration.runtime_config import load_configuration


class RuntimeConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.config = Path(self.temp.name) / "config.json"
        self.token = Path(self.temp.name) / "token"
        self.token.write_text("x" * 48)
        self.token.chmod(0o600)
        self.data = {
            "schema_version": 1, "orchestrator_id": "default",
            "targets": [{"id": "qa-host", "actions": ["prepare", "deploy", "approve"]}],
            "projects": [{
                "project_id": "pcc", "environment_id": "qa", "target_id": "qa-host",
                "repository_url": "https://example.invalid/pcc.git",
                "branch": "qa", "allowed_actions": ["prepare", "deploy"]
            }]
        }

    def load(self):
        self.config.write_text(json.dumps(self.data))
        return load_configuration(self.config, self.token)

    def test_valid_portable_configuration(self):
        settings, inventory, token = self.load()
        self.assertEqual(settings.orchestrator_id, "default")
        self.assertEqual(inventory["bindings"][0]["target_id"], "qa-host")
        self.assertEqual(len(token), 48)

    def test_unknown_target_rejected(self):
        self.data["projects"][0]["target_id"] = "missing"
        with self.assertRaises(ValueError):
            self.load()

    def test_duplicate_binding_rejected(self):
        self.data["projects"].append(dict(self.data["projects"][0]))
        with self.assertRaises(ValueError):
            self.load()

    def test_insecure_token_permissions_rejected(self):
        self.token.chmod(0o644)
        with self.assertRaises(ValueError):
            self.load()


if __name__ == "__main__":
    unittest.main()
