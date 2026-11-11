import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from default_deployer.core import ConfigError
from default_deployer.deployment import DeploymentError, preflight

SHA = "a" * 40

def config(root):
    return {"schema_version": 1, "targets": [{"id": "qa", "environment": "qa",
        "deployment_root": str(root / "apps"), "runtime_root": str(root / "runtime")}],
        "projects": [{"id": "example", "target_id": "qa",
            "repository": "https://git.example.test/team/example.git", "branch": "qa",
            "deployment_path": str(root / "apps" / "example"), "compose_file": "compose.yml",
            "runtime_path": str(root / "runtime" / "example"),
            "env_file": ".env", "persistence": ["data"]}]}

class TestPreflight(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = self.root / "state"
        self.state.mkdir()
        self.config = self.root / "config.json"
        self.config.write_text(json.dumps(config(self.root)))
        self.source = self.state / "example--qa.source"
        self.source.mkdir()
        (self.source / "compose.yml").write_text("services: {}\n")
        self.runtime = self.root / "runtime" / "example"
        self.runtime.mkdir(parents=True)
        (self.runtime / ".env").write_text("EXAMPLE=test\n")
        self.record = self.state / "example--qa.prepared.json"
        self.record.write_text(json.dumps({"project_id": "example", "target_id": "qa",
            "prepared_commit": SHA, "repository": "https://git.example.test/team/example.git",
            "branch": "qa"}))

    @patch("default_deployer.deployment.subprocess.run")
    def test_ready(self, run):
        run.return_value = SimpleNamespace(stdout=SHA + "\n")
        self.assertEqual(preflight(self.config, self.state, "example", "qa", SHA)["state"], "ready")

    @patch("default_deployer.deployment.subprocess.run")
    def test_commit_mismatch(self, run):
        run.return_value = SimpleNamespace(stdout="b" * 40)
        with self.assertRaises(DeploymentError):
            preflight(self.config, self.state, "example", "qa", SHA)

    def test_no_record(self):
        self.record.unlink()
        with self.assertRaises(DeploymentError):
            preflight(self.config, self.state, "example", "qa", SHA)

    def test_wrong_record(self):
        self.record.write_text(json.dumps({"project_id": "example", "target_id": "qa",
            "prepared_commit": "b" * 40}))
        with self.assertRaises(DeploymentError):
            preflight(self.config, self.state, "example", "qa", SHA)

    def test_missing_env(self):
        (self.runtime / ".env").unlink()
        with self.assertRaises(DeploymentError):
            preflight(self.config, self.state, "example", "qa", SHA)

    def test_unsafe_source(self):
        import shutil
        shutil.rmtree(self.source)
        self.source.symlink_to(self.runtime, target_is_directory=True)
        with self.assertRaises(DeploymentError):
            preflight(self.config, self.state, "example", "qa", SHA)

    def test_invalid_sha(self):
        with self.assertRaises(ConfigError):
            preflight(self.config, self.state, "example", "qa", "main")

if __name__ == "__main__":
    unittest.main()
