import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.deployer_capabilities import capabilities, inventory, lab_candidate, lab_simulation
from default_deployer.recovery import append_operation_event


class PCCDeployerCapabilitiesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.config = root / "deployer.json"
        self.state = root / "state"
        self.state.mkdir(mode=0o700)
        self.config.write_text(json.dumps({
            "schema_version": 1,
            "targets": [{"id": "qa", "environment": "qa",
                         "deployment_root": "/srv/apps", "runtime_root": "/srv/runtime"}],
            "projects": [{"id": "example", "target_id": "qa",
                          "repository": "https://git.example.test/example.git",
                          "branch": "qa", "deployment_path": "/srv/apps/example",
                          "compose_file": "compose.yml",
                          "runtime_path": "/srv/runtime/example",
                          "env_file": ".env", "persistence": ["data"]}]
        }))
        env = patch.dict(os.environ, {
            "PCC_DEPLOYER_CONFIG_FILE": str(self.config),
            "PCC_DEPLOYER_STATE_ROOT": str(self.state),
        })
        env.start()
        self.addCleanup(env.stop)

    def payload(self):
        response = inventory()
        return response.status_code, json.loads(response.body)

    def test_capabilities_never_claim_live_execution(self):
        self.assertFalse(capabilities()["live_deployment_enabled"])

    def test_inventory_is_read_only_and_redacted(self):
        code, result = self.payload()
        self.assertEqual(code, 200)
        self.assertEqual(result["bindings"][0]["project_id"], "example")
        self.assertNotIn("repository", str(result))
        self.assertNotIn("/srv/", str(result))

    def test_interrupted_operation_is_reported(self):
        append_operation_event(self.state, "example", "qa", "operation_0001",
                               "a" * 40, "started")
        code, result = self.payload()
        self.assertEqual(code, 200)
        self.assertTrue(result["bindings"][0]["requires_manual_recovery"])

    def test_missing_configuration_is_explicit(self):
        with patch.dict(os.environ, {"PCC_DEPLOYER_CONFIG_FILE": "",
                                     "PCC_DEPLOYER_STATE_ROOT": ""}):
            code, result = self.payload()
        self.assertEqual(code, 200)
        self.assertFalse(result["configured"])

    def test_lab_candidate_compatible_without_writes(self):
        before = self.config.read_bytes()
        result = json.loads(lab_candidate().body)
        self.assertEqual(result["status"], "compatible")
        self.assertFalse(result["registered"])
        self.assertFalse(result["deployable"])
        self.assertNotIn("/srv/", str(result))
        self.assertNotIn("repository", str(result))
        self.assertEqual(self.config.read_bytes(), before)

    def test_lab_physical_verification_never_enables_registration(self):
        before = self.config.read_bytes()
        for verified in (True, False):
            with self.subTest(verified=verified), patch(
                "app.deployer_capabilities.verify_physical_isolation"
            ) as verify:
                if not verified:
                    from default_deployer.core import ConfigError
                    verify.side_effect = ConfigError("unsafe")
                result = json.loads(lab_candidate().body)
                self.assertEqual(result["status"], "compatible")
                self.assertEqual(result["physical_isolation"],
                                 "verified" if verified else "not_verified")
                self.assertFalse(result["registration_enabled"])
                self.assertFalse(result["deployable"])
                verify.assert_called_once()
        self.assertEqual(self.config.read_bytes(), before)

    def test_lab_candidate_conflict(self):
        raw = json.loads(self.config.read_text())
        raw["targets"][0]["deployment_root"] = "/srv"
        self.config.write_text(json.dumps(raw))
        self.assertEqual(json.loads(lab_candidate().body)["status"], "conflict")

    def test_lab_candidate_missing_config(self):
        with patch.dict(os.environ, {"PCC_DEPLOYER_CONFIG_FILE": ""}):
            self.assertEqual(json.loads(lab_candidate().body)["status"], "not_configured")

    def test_lab_candidate_invalid_config(self):
        self.config.write_text("invalid")
        self.assertEqual(json.loads(lab_candidate().body)["status"], "unavailable")

    def test_simulation_ignores_active_configuration(self):
        self.config.write_bytes(b"invalid active configuration")
        before = self.config.read_bytes()
        paths = sorted(self.config.parent.rglob("*"))
        result = json.loads(lab_simulation().body)
        self.assertEqual(result["mode"], "synthetic_transaction")
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual(len(result["steps"]), 6)
        self.assertTrue(result["restored_exactly"])
        self.assertTrue(result["filesystem_transaction_checked"])
        self.assertTrue(result["temporary_isolation_checked"])
        for flag in ("registered", "deployable", "registration_enabled",
                     "physical_isolation_checked"):
            self.assertFalse(result[flag])
        self.assertEqual(self.config.read_bytes(), before)
        self.assertEqual(sorted(self.config.parent.rglob("*")), paths)

    def test_simulation_contract_keeps_real_actions_disabled(self):
        result = json.loads(lab_candidate().body)
        self.assertTrue(result["simulation_enabled"])
        self.assertFalse(result["registration_enabled"])
        self.assertFalse(result["recovery_enabled"])
        self.assertEqual(result["authorization"]["state"], "disabled")

    def test_corruption_fails_closed(self):
        (self.state / "example--qa.operations.jsonl").write_text("invalid")
        code, result = self.payload()
        self.assertEqual(code, 503)
        self.assertEqual(result["status"], "unavailable")

if __name__ == "__main__":
    unittest.main()
