import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.orchestration.registry_inspection import (
    inspect_registry_entry, RegistryInspectionError,
)


class RegistryInspectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "registry.json"
        self.entry = {
            "id": "default", "adapter_kind": "native-v1",
            "endpoint": "https://default-orchestrator:8789",
            "credential_ref": "credential:orchestrator/default",
            "enabled": True,
        }
        self.write([self.entry])

    def write(self, entries):
        self.path.write_text(json.dumps({
            "schema_version": 1, "orchestrators": entries,
        }), encoding="utf-8")

    @patch("app.orchestration.registry_inspection.inspect_with_pcc_credentials")
    def test_inspects_only_selected_entry(self, inspect):
        inspect.return_value = {"orchestrator_id": "default"}
        self.assertEqual(
            inspect_registry_entry(self.path, "default")["orchestrator_id"],
            "default",
        )
        self.assertEqual(inspect.call_args.args[0].id, "default")

    @patch("app.orchestration.registry_inspection.inspect_with_pcc_credentials")
    def test_disabled_never_connects(self, inspect):
        self.write([dict(self.entry, enabled=False)])
        with self.assertRaises(RegistryInspectionError):
            inspect_registry_entry(self.path, "default")
        inspect.assert_not_called()

    @patch("app.orchestration.registry_inspection.inspect_with_pcc_credentials")
    def test_unknown_never_connects(self, inspect):
        with self.assertRaises(RegistryInspectionError):
            inspect_registry_entry(self.path, "other")
        inspect.assert_not_called()

    @patch("app.orchestration.registry_inspection.inspect_with_pcc_credentials")
    def test_invalid_registry_never_connects(self, inspect):
        self.path.write_text("{invalid", encoding="utf-8")
        with self.assertRaises(RegistryInspectionError):
            inspect_registry_entry(self.path, "default")
        inspect.assert_not_called()


if __name__ == "__main__":
    unittest.main()
