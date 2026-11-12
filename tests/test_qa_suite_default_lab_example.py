"""Offline contract tests: no Git, Docker, or real host is contacted."""
import json
import unittest
from pathlib import Path
from default_deployer.core import parse_config, ConfigError

ROOT = Path(__file__).resolve().parents[1] / "examples" / "qa-suite-default-lab"

class LabExampleTests(unittest.TestCase):
    def test_configuration_is_valid_but_inert(self):
        raw = json.loads((ROOT / "default-deployer.config.example.json").read_text())
        targets, projects = parse_config(raw)
        self.assertEqual(set(targets), {"test-qa"})
        project = projects["test-qa-suite-default-lab", "test-qa"]
        self.assertEqual(project.branch, "qa")
        self.assertEqual(project.persistence, ())
        self.assertEqual(project.deployment_path.parent, targets["test-qa"].deployment_root)
        self.assertEqual(project.compose_file, "compose.yaml")
        self.assertIn(".invalid/", project.repository)

    def test_source_is_isolated_and_not_auto_deployed(self):
        compose = (ROOT / "compose.yaml").read_text()
        self.assertIn("internal: true", compose)
        self.assertIn('restart: "no"', compose)
        self.assertNotIn("ports:", compose)
        self.assertNotIn("volumes:", compose)
        self.assertNotIn("network_mode:", compose)
        self.assertNotIn("external:", compose)
        self.assertTrue((ROOT / "Dockerfile").is_file())
        self.assertTrue((ROOT / "index.html").is_file())

    def test_rejects_production_target(self):
        raw = json.loads((ROOT / "default-deployer.config.example.json").read_text())
        raw["projects"][0]["deployment_path"] = "/opt/webapps/qa-suite"
        with self.assertRaises(ConfigError):
            parse_config(raw)

if __name__ == "__main__":
    unittest.main()
