"""Strict offline preflight; example never registers a real binding."""
import json
import tempfile
import subprocess
import sys
import unittest
from pathlib import Path
from default_deployer.core import ConfigError
from examples.qa_suite_default_lab_preflight import check_example

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/qa-suite-default-lab/default-deployer.config.example.json"

class LabPreflightTests(unittest.TestCase):
    def test_inert_example(self):
        self.assertEqual(check_example(EXAMPLE), {"project_id":"test-qa-suite-default-lab",
            "target_id":"test-qa","valid":True,"configured":False,"deployable":False})

    def test_module_entrypoint(self):
        result = subprocess.run(
            [sys.executable, "-m", "examples.qa_suite_default_lab_preflight"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        self.assertEqual(json.loads(result.stdout), check_example(EXAMPLE))

    def test_rejects_non_test_environment(self):
        raw = json.loads(EXAMPLE.read_text())
        raw["targets"][0]["environment"] = "production"
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"config.json";p.write_text(json.dumps(raw))
            with self.assertRaises(ConfigError):check_example(p)

    def test_rejects_real_repository(self):
        raw = json.loads(EXAMPLE.read_text())
        raw["projects"][0]["repository"] = "https://git.uriester.cat/Uriester/qa-suite-default-lab.git"
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"config.json";p.write_text(json.dumps(raw))
            with self.assertRaises(ConfigError):check_example(p)

    def test_rejects_persistent_data(self):
        raw = json.loads(EXAMPLE.read_text())
        raw["projects"][0]["persistence"] = ["data"]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "config.json"
            p.write_text(json.dumps(raw))
            with self.assertRaises(ConfigError):
                check_example(p)

    def test_rejects_non_qa_branch(self):
        raw = json.loads(EXAMPLE.read_text())
        raw["projects"][0]["branch"] = "main"
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "config.json"
            p.write_text(json.dumps(raw))
            with self.assertRaises(ConfigError):
                check_example(p)

    def test_rejects_wrong_runtime_root(self):
        raw = json.loads(EXAMPLE.read_text())
        raw["projects"][0]["runtime_path"] = "/srv/other/runtime/test-qa-suite-default-lab"
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "config.json"
            p.write_text(json.dumps(raw))
            with self.assertRaises(ConfigError):
                check_example(p)

    def test_rejects_extra_binding(self):
        raw = json.loads(EXAMPLE.read_text())
        extra = dict(raw["projects"][0])
        extra["id"] = "test-other-project"
        extra["deployment_path"] += "-other"
        extra["runtime_path"] += "-other"
        raw["projects"].append(extra)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "config.json"
            p.write_text(json.dumps(raw))
            with self.assertRaises(ConfigError):
                check_example(p)

    def test_rejects_wrong_project_identity(self):
        raw = json.loads(EXAMPLE.read_text())
        raw["projects"][0]["id"] = "test-other-lab"
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "config.json"
            p.write_text(json.dumps(raw))
            with self.assertRaises(ConfigError):
                check_example(p)

    def test_rejects_wrong_target_identity(self):
        raw = json.loads(EXAMPLE.read_text())
        raw["targets"][0]["id"] = "test-other-target"
        raw["projects"][0]["target_id"] = "test-other-target"
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "config.json"
            p.write_text(json.dumps(raw))
            with self.assertRaises(ConfigError):
                check_example(p)

if __name__ == "__main__":unittest.main()
