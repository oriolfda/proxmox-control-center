import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app.deployer_capabilities import git_qa_versions

class GitQAVersionsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name)
        self.config=root/"config.json"
        self.config.write_text(json.dumps({"schema_version":1,
            "targets":[{"id":"test-qa","environment":"qa","deployment_root":str(root/"deploy"),
                        "runtime_root":str(root/"runtime")}],
            "projects":[{"id":"test-app","target_id":"test-qa",
                         "repository":"https://example.invalid/app.git","branch":"qa",
                         "deployment_path":str(root/"deploy"/"app"),
                         "compose_file":"compose.yaml","runtime_path":str(root/"runtime"/"app"),
                         "env_file":".env","persistence":[]}]}))
        env=patch.dict(os.environ,{"PCC_DEPLOYER_CONFIG_FILE":str(self.config)})
        env.start()
        self.addCleanup(env.stop)

    def test_sha_available(self):
        with patch("app.deployer_capabilities.subprocess.run",
                   return_value=subprocess.CompletedProcess([],0,"a"*40+"\trefs/heads/qa\n","")):
            response=git_qa_versions()
        row=json.loads(response.body)["versions"][0]
        self.assertEqual(row["commit"],"a"*40)
        self.assertTrue(row["available"])

    def test_git_failure_is_visible(self):
        with patch("app.deployer_capabilities.subprocess.run",
                   side_effect=subprocess.TimeoutExpired("git",8)):
            response=git_qa_versions()
        row=json.loads(response.body)["versions"][0]
        self.assertFalse(row["available"])
        self.assertIsNone(row["commit"])

    def test_unconfigured(self):
        with patch.dict(os.environ,{"PCC_DEPLOYER_CONFIG_FILE":""}):
            response=git_qa_versions()
        self.assertFalse(json.loads(response.body)["configured"])

if __name__=="__main__":
    unittest.main()
