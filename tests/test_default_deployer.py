import json
import tempfile
import unittest
from pathlib import Path
from default_deployer.core import ConfigError, parse_config, plan

def fixture():
    return {"schema_version": 1, "targets": [
        {"id": "qa", "environment": "qa", "deployment_root": "/srv/apps", "runtime_root": "/srv/runtime"}],
        "projects": [{"id": "example", "target_id": "qa", "repository": "https://git.example.test/team/example.git",
                      "branch": "qa", "deployment_path": "/srv/apps/example", "compose_file": "compose.yml",
                      "runtime_path": "/srv/runtime/example", "env_file": ".env", "persistence": ["data"]}]}

class TestDefaultDeployer(unittest.TestCase):
    def test_valid(self):
        targets, projects = parse_config(fixture())
        self.assertEqual((len(targets), len(projects)), (1, 1))

    def test_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "config.json"
            file.write_text(json.dumps(fixture()))
            result = plan(file, "example", "qa", "a" * 40)
            self.assertFalse(result["execution_available"])

    def test_reject_escape(self):
        config = fixture()
        config["projects"][0]["deployment_path"] = "/srv/apps/../secrets"
        with self.assertRaises(ConfigError):
            parse_config(config)

    def test_reject_outside_root(self):
        config = fixture()
        config["projects"][0]["deployment_path"] = "/opt/other"
        with self.assertRaises(ConfigError):
            parse_config(config)

    def test_reject_persistence_traversal(self):
        config = fixture()
        config["projects"][0]["persistence"] = ["../data"]
        with self.assertRaises(ConfigError):
            parse_config(config)

    def test_reject_duplicate_paths(self):
        config = fixture()
        config["projects"].append({**config["projects"][0], "id": "other"})
        with self.assertRaises(ConfigError):
            parse_config(config)

    def test_reject_unknown_target(self):
        config = fixture()
        config["projects"][0]["target_id"] = "prod"
        with self.assertRaises(ConfigError):
            parse_config(config)

    def test_reject_sha(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "config.json"
            file.write_text(json.dumps(fixture()))
            with self.assertRaises(ConfigError):
                plan(file, "example", "qa", "main")

if __name__ == "__main__":
    unittest.main()
