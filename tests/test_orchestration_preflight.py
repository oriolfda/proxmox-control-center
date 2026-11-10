import json
import tempfile
import unittest
from pathlib import Path

from app.orchestration.preflight import inspect_default_preflight


class DefaultPreflightTests(unittest.TestCase):
    def test_missing_configuration_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            result = inspect_default_preflight(directory)
            self.assertFalse(result["ready"])
            self.assertFalse(result["registered"])
            self.assertFalse(result["credential_configured"])
            self.assertNotIn("token", json.dumps(result).lower().replace("token_present", ""))

    def test_registry_only_does_not_imply_readiness(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "orchestrators").mkdir()
            (root / "orchestrators/registry.json").write_text(json.dumps({
                "schema_version": 1,
                "orchestrators": [{
                    "id": "default",
                    "adapter_kind": "native-v1",
                    "endpoint": "https://default-orchestrator:8789",
                    "credential_ref": "credential:orchestrator/default",
                    "enabled": True,
                }]
            }))
            result = inspect_default_preflight(root)
            self.assertTrue(result["registered"])
            self.assertFalse(result["ready"])


if __name__ == "__main__":
    unittest.main()
