import json
from pathlib import Path
import tempfile
import unittest

from app.deployer_bootstrap import initialize
from default_deployer.core import load_config


class DeployerBootstrapTests(unittest.TestCase):
    def test_initializes_and_preserves_configuration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "deployer"
            config = root / "config.json"
            state = root / "state"
            sandbox = root / "deployments"
            initialize(config, state, sandbox)
            self.assertEqual(load_config(config), ({}, {}))
            self.assertEqual(state.stat().st_mode & 0o777, 0o700)
            self.assertEqual(sandbox.stat().st_mode & 0o777, 0o700)
            self.assertEqual(config.stat().st_mode & 0o777, 0o600)
            original = json.loads(config.read_text())
            original["targets"].append({"id": "qa", "environment": "test",
                                        "deployment_root": str(sandbox),
                                        "runtime_root": str(root / "runtime")})
            config.write_text(json.dumps(original))
            initialize(config, state, sandbox)
            self.assertEqual(json.loads(config.read_text()), original)
