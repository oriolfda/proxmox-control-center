import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from default_deployer.core import ConfigError
from default_deployer.prepare import PreparationError, prepare

def config():
    return {"schema_version": 1, "targets": [
        {"id": "qa", "environment": "qa", "deployment_root": "/srv/apps",
         "runtime_root": "/srv/runtime"}],
        "projects": [{"id": "example", "target_id": "qa",
                      "repository": "https://git.example.test/team/example.git",
                      "branch": "qa", "deployment_path": "/srv/apps/example",
                      "compose_file": "compose.yml", "runtime_path": "/srv/runtime/example",
                      "env_file": ".env", "persistence": ["data"]}]}

class TestPrepare(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "config.json"
        self.path.write_text(json.dumps(config()))
        self.state = Path(self.tmp.name) / "state"

    def call(self, **kw):
        return prepare(self.path, self.state, "example", "qa", "a" * 40, **kw)

    def test_opt_in_required(self):
        with self.assertRaises(PreparationError):
            self.call()
        self.assertFalse(self.state.exists())

    def test_sha_required(self):
        with self.assertRaises(ConfigError):
            prepare(self.path, self.state, "example", "qa", "main", execute=True)
        self.assertFalse(self.state.exists())

    def test_unknown_binding(self):
        with self.assertRaises(ConfigError):
            prepare(self.path, self.state, "other", "qa", "a" * 40, execute=True)
        self.assertFalse(self.state.exists())

    def test_git_failure_does_not_publish(self):
        with patch("default_deployer.prepare._run_git", side_effect=PreparationError("failure")):
            with self.assertRaises(PreparationError):
                self.call(execute=True)
        self.assertFalse(list(self.state.glob("*.source")))
        self.assertFalse(list(self.state.glob("*.prepared.json")))

    def test_sha_mismatch_does_not_publish(self):
        with patch("default_deployer.prepare._run_git", side_effect=["", "b" * 40]):
            with self.assertRaises(PreparationError):
                self.call(execute=True)
        self.assertFalse(list(self.state.glob("*.source")))

    def test_successful_prepare(self):
        with patch("default_deployer.prepare._run_git", side_effect=["", "a" * 40, "", "a" * 40]):
            result = self.call(execute=True)
        self.assertEqual(result["state"], "prepared")
        record = json.loads(next(self.state.glob("*.prepared.json")).read_text())
        self.assertEqual(record["prepared_commit"], "a" * 40)

    def test_symlink_state_root(self):
        actual = Path(self.tmp.name) / "actual"
        actual.mkdir()
        self.state.symlink_to(actual, target_is_directory=True)
        with self.assertRaises(ConfigError):
            self.call(execute=True)

if __name__ == "__main__":
    unittest.main()
