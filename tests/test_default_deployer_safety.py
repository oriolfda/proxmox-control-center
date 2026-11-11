import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from default_deployer.core import ConfigError
from default_deployer.safety import safe_state_root, binding_lock
from default_deployer.compose_check import check_compose
from default_deployer.deployment import DeploymentError

SHA = "a" * 40

class SafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "state"
        self.root.mkdir(mode=0o700)

    def test_safe_root(self):
        self.assertEqual(safe_state_root(self.root), self.root)

    def test_reject_symlink_ancestor(self):
        (self.base / "alias").symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ConfigError):
            safe_state_root(self.base / "alias" / "child")

    def test_reject_world_readable_root(self):
        self.root.chmod(0o755)
        with self.assertRaises(ConfigError):
            safe_state_root(self.root)

    def test_lock_is_exclusive(self):
        import fcntl
        with binding_lock(self.root, "example", "qa"):
            with self.assertRaises(BlockingIOError):
                with binding_lock(self.root, "example", "qa"):
                    pass

    def test_reject_lock_symlink(self):
        (self.root / "example--qa.lock").symlink_to(self.base / "victim")
        with self.assertRaises(OSError):
            with binding_lock(self.root, "example", "qa"):
                pass

    def _config(self):
        obj = {"schema_version": 1, "targets": [{"id": "qa", "environment": "qa",
            "deployment_root": str(self.base / "apps"), "runtime_root": str(self.base / "runtime")}],
            "projects": [{"id": "example", "target_id": "qa",
            "repository": "https://git.example.test/team/example.git", "branch": "qa",
            "deployment_path": str(self.base / "apps" / "example"), "compose_file": "compose.yml",
            "runtime_path": str(self.base / "runtime" / "example"), "env_file": ".env",
            "persistence": ["data"]}]}
        file = self.base / "config.json"
        file.write_text(json.dumps(obj))
        return file

    @patch("default_deployer.compose_check.subprocess.run")
    @patch("default_deployer.compose_check.preflight")
    def test_compose_check_only_runs_config(self, preflight, run):
        preflight.return_value = {"state": "ready"}
        run.return_value = SimpleNamespace(returncode=0)
        result = check_compose(self._config(), self.root, "example", "qa", SHA)
        self.assertTrue(result["compose_valid"])
        argv = run.call_args.args[0]
        self.assertEqual(argv[-2:], ["config", "--quiet"])
        self.assertNotIn("up", argv)
        self.assertNotIn("down", argv)

    @patch("default_deployer.compose_check.subprocess.run")
    @patch("default_deployer.compose_check.preflight")
    def test_compose_failure(self, preflight, run):
        preflight.return_value = {"state": "ready"}
        run.return_value = SimpleNamespace(returncode=1)
        with self.assertRaises(DeploymentError):
            check_compose(self._config(), self.root, "example", "qa", SHA)

if __name__ == "__main__":
    unittest.main()
