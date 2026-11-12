"""Fast end-to-end Git -> QA transaction -> durable approval, without Docker/network."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.orchestration.qa_deployer_bridge import QABridge
from default_deployer.prepare import PreparationError, prepare, _run_git
from default_deployer.recovery import assess_recovery


class FakeRunner:
    def __init__(self):
        self.events = []
    def stop(self, path):
        self.events.append("stop")
        return True
    def start(self, path):
        self.events.append("start")
        return True
    def health(self, path):
        self.events.append("health")
        return True


def git(*args, cwd=None):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True,
                                   stderr=subprocess.DEVNULL).strip()


class VerifiedQAPipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root / "repository"
        self.repo.mkdir()
        git("init", "-q", "-b", "qa", cwd=self.repo)
        git("config", "user.email", "test@example.invalid", cwd=self.repo)
        git("config", "user.name", "CI fixture", cwd=self.repo)
        (self.repo / "app.txt").write_text("verified-new")
        git("add", "app.txt", cwd=self.repo)
        git("commit", "-qm", "qa fixture", cwd=self.repo)
        self.sha = git("rev-parse", "HEAD", cwd=self.repo)
        self.state = self.root / "state"
        self.state.mkdir(mode=0o700)
        self.dest = self.root / "destination"
        self.dest.mkdir()
        (self.dest / "app.txt").write_text("old")
        (self.dest / "data").mkdir()
        (self.dest / "data" / "keep.txt").write_text("persistent")
        self.config = self.root / "config.json"
        self.config.write_text(json.dumps({
            "schema_version": 1,
            "targets": [{"id": "test-qa", "environment": "qa",
                         "deployment_root": str(self.root),
                         "runtime_root": str(self.root / "runtime")}],
            "projects": [{"id": "test-app", "target_id": "test-qa",
                          "repository": "https://example.invalid/test.git",
                          "branch": "qa", "deployment_path": str(self.dest),
                          "compose_file": "compose.yml",
                          "runtime_path": str(self.root / "runtime" / "app"),
                          "env_file": ".env", "persistence": ["data"]}]}))
        self.runner = FakeRunner()

    def _prepare(self, sha):
        def local_clone(*args, **kwargs):
            # Only replace the configured test URL. Run actual Git for every step.
            mapped = tuple(str(self.repo) if arg == "https://example.invalid/test.git"
                           else arg for arg in args)
            return _run_git(*mapped, **kwargs)
        with patch("default_deployer.prepare._run_git", side_effect=local_clone):
            return prepare(self.config, self.state, "test-app", "test-qa", sha, execute=True)

    def test_verified_git_deploy_and_approval_survive_restart(self):
        prepared = self._prepare(self.sha)
        self.assertEqual(prepared["commit"], self.sha)
        checkout = self.state / "test-app--test-qa.source"
        self.assertEqual(git("rev-parse", "HEAD", cwd=checkout), self.sha)
        source = self.root / "export"
        shutil.copytree(checkout, source, ignore=shutil.ignore_patterns(".git"))
        bridge = QABridge(self.state, "test-app", "test-qa",
                          source, self.dest, ["data"], self.runner)
        result = bridge.deploy("operation_0001", self.sha, execute=True)
        self.assertEqual(result.state, "deployed")
        self.assertEqual((self.dest / "app.txt").read_text(), "verified-new")
        self.assertEqual((self.dest / "data" / "keep.txt").read_text(), "persistent")
        fresh = QABridge(self.state, "test-app", "test-qa",
                         source, self.dest, ["data"], FakeRunner())
        self.assertTrue(fresh.status()["ready_for_manual_validation"])
        fresh.validate("operation_0001", self.sha, approved=True)
        self.assertTrue(QABridge(self.state, "test-app", "test-qa",
                                 source, self.dest, ["data"], FakeRunner())
                        .status()["deployment"].validated)
        self.assertFalse(assess_recovery(self.state, "test-app", "test-qa")
                         ["requires_manual_recovery"])
        self.assertEqual(self.runner.events, ["stop", "start", "health"])

    def test_wrong_sha_cannot_prepare_or_deploy(self):
        with self.assertRaises(PreparationError):
            self._prepare("f" * 40)
        self.assertFalse((self.state / "test-app--test-qa.source").exists())
        self.assertEqual((self.dest / "app.txt").read_text(), "old")
        self.assertFalse(list(self.state.glob("*.operations.jsonl")))


if __name__ == "__main__":
    unittest.main()
