import os
import unittest
from unittest.mock import patch
from app.orchestration.lifecycle import require_coordination
from app.orchestration.readiness import public_lifecycle_readiness

class IntegratedOrchestratorTests(unittest.TestCase):
    def test_local_policy_is_required(self):
        intent = dict(project_id="demo", target_id="test-qa", action="deploy", commit="a"*40)
        with patch.dict(os.environ, {"PCC_NATIVE_COORDINATION":"1", "PCC_DEPLOYER_CONFIG_FILE":"/test/config.json"}):
            with patch("app.orchestration.lifecycle.coordinate", return_value={"accepted":True, **intent}) as policy:
                require_coordination("demo", "test-qa", "deploy", "a"*40)
                policy.assert_called_once_with("/test/config.json", intent)
            with patch("app.orchestration.lifecycle.coordinate", side_effect=ValueError("denied")):
                with self.assertRaises(RuntimeError):
                    require_coordination("demo", "test-qa", "deploy", "a"*40)

    def test_integrated_lifecycle(self):
        result = public_lifecycle_readiness({"integrated":True})
        self.assertEqual(result["upgrade"], "with_pcc")
        self.assertFalse(result["execution_authorized"])
