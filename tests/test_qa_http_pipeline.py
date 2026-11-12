"""Fast HTTP integration: PCC routes -> Git prepare -> simulated QA -> approval."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.orchestration.qa_api import router
from default_deployer.prepare import _run_git


class FakeDockerRunner:
    def __init__(self, *args, **kwargs):
        self.calls = []
    def stop(self, path):
        self.calls.append("stop")
        return True
    def start(self, path):
        self.calls.append("start")
        return True
    def health(self, path):
        self.calls.append("health")
        return True


def git(*args, cwd=None):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True,
                                   stderr=subprocess.DEVNULL).strip()


class HttpQAPipelineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        repo = root / "repo"
        repo.mkdir()
        git("init", "-q", "-b", "qa", cwd=repo)
        git("config", "user.email", "fixture@example.invalid", cwd=repo)
        git("config", "user.name", "QA fixture", cwd=repo)
        (repo / "compose.yaml").write_text("services: {}\n")
        (repo / "version.txt").write_text("new-version")
        git("add", ".", cwd=repo)
        git("commit", "-qm", "fixture", cwd=repo)
        self.sha = git("rev-parse", "HEAD", cwd=repo)
        self.repo = repo
        self.sandbox = root / "sandbox"
        self.sandbox.mkdir()
        self.dest = self.sandbox / "test-app"
        self.dest.mkdir()
        (self.dest / "compose.yaml").write_text("services: {}\n")
        (self.dest / "version.txt").write_text("old-version")
        (self.dest / "data").mkdir()
        (self.dest / "data" / "keep").write_text("retained")
        self.state = root / "state"
        self.state.mkdir(mode=0o700)
        self.config = root / "config.json"
        self.config.write_text(json.dumps({
            "schema_version": 1,
            "targets": [{"id":"test-qa","environment":"qa",
                         "deployment_root":str(self.sandbox),
                         "runtime_root":str(root / "runtime")}],
            "projects": [{"id":"test-app","target_id":"test-qa",
                          "repository":"https://example.invalid/test.git",
                          "branch":"qa","deployment_path":str(self.dest),
                          "compose_file":"compose.yaml",
                          "runtime_path":str(root / "runtime" / "app"),
                          "env_file":".env","persistence":["data"]}]}))
        env = patch.dict(os.environ, {
            "PCC_DEPLOYER_CONFIG_FILE":str(self.config),
            "PCC_DEPLOYER_STATE_ROOT":str(self.state),
            "PCC_QA_TEST_SANDBOX_ROOT":str(self.sandbox),
            "PCC_QA_TEST_DEPLOY_API_ENABLED":"1",
            "PCC_QA_APPROVAL_API_ENABLED":"1",
            "PCC_QA_APPROVAL_TOKEN":"a"*40})
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(FastAPI())
        self.client.app.include_router(router)
        self.url = "/api/orchestrators/default/qa/test-app/test-qa"
        self.headers = {"X-PCC-QA-Approval-Token":"a"*40}

    def _local_git(self, *args, **kwargs):
        args = tuple(str(self.repo) if x == "https://example.invalid/test.git" else x for x in args)
        return _run_git(*args, **kwargs)

    def test_http_git_deploy_status_and_approval(self):
        with patch("default_deployer.prepare._run_git", side_effect=self._local_git), \
             patch("default_deployer.docker_test_runner.DockerTestRunner", FakeDockerRunner):
            response = self.client.post(self.url + "/deploy-test", headers=self.headers,
                                        json={"operation_id":"operation_0001",
                                              "commit":self.sha,"confirmed":True})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual((self.dest / "version.txt").read_text(),"new-version")
        self.assertEqual((self.dest / "data" / "keep").read_text(),"retained")
        status = self.client.get(self.url).json()
        self.assertTrue(status["ready_for_manual_validation"])
        self.assertEqual(status["commit"],self.sha)
        approval = {"operation_id":"operation_0001","commit":self.sha,"approved":True}
        self.assertEqual(self.client.post(self.url + "/approve",json=approval).status_code,403)
        approved = self.client.post(self.url + "/approve",headers=self.headers,json=approval)
        self.assertEqual(approved.status_code,200,approved.text)
        self.assertTrue(self.client.get(self.url).json()["validated"])
        self.assertEqual(self.client.post(self.url + "/approve",headers=self.headers,
                                          json=approval).status_code,409)

    def test_mismatched_sha_never_deploys(self):
        with patch("default_deployer.prepare._run_git", side_effect=self._local_git), \
             patch("default_deployer.docker_test_runner.DockerTestRunner", FakeDockerRunner):
            response = self.client.post(self.url + "/deploy-test",headers=self.headers,
                                        json={"operation_id":"operation_0002",
                                              "commit":"f"*40,"confirmed":True})
        self.assertEqual(response.status_code,503)
        self.assertEqual((self.dest / "version.txt").read_text(),"old-version")
        self.assertIsNone(self.client.get(self.url).json()["operation_id"])

    def test_disabled_endpoint_rejects_before_git(self):
        with patch.dict(os.environ, {"PCC_QA_TEST_DEPLOY_API_ENABLED":"0"}), \
             patch("default_deployer.prepare.prepare") as prep:
            response = self.client.post(self.url + "/deploy-test",headers=self.headers,
                                        json={"operation_id":"operation_0003",
                                              "commit":self.sha,"confirmed":True})
            self.assertEqual(response.status_code,403)
            prep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
