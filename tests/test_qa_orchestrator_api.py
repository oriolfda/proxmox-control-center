import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app.orchestration.qa_api import qa_status, qa_approve
from default_deployer.recovery import append_operation_event

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.state = root / "state"
        self.state.mkdir(mode=0o700)
        self.config = root / "config.json"
        self.config.write_text(json.dumps({"schema_version":1,"targets":[{
            "id":"qa","environment":"qa","deployment_root":str(root / "deploy"),
            "runtime_root":str(root / "runtime")}],"projects":[{
            "id":"fixture","target_id":"qa","repository":"https://example.org/repo.git",
            "branch":"qa","deployment_path":str(root / "deploy" / "app"),
            "compose_file":"compose.yaml","runtime_path":str(root / "runtime" / "app"),
            "env_file":".env","persistence":["data"]}]}))
        self.env = patch.dict(os.environ, {
            "PCC_DEPLOYER_CONFIG_FILE":str(self.config),
            "PCC_DEPLOYER_STATE_ROOT":str(self.state),
            "PCC_QA_APPROVAL_API_ENABLED":"1",
            "PCC_QA_APPROVAL_TOKEN":"a" * 40})
        self.env.start()
        self.addCleanup(self.env.stop)
        for event in ["started","staged","stopped","installed","healthy"]:
            append_operation_event(self.state,"fixture","qa","operation_0001","b"*40,event)

    def test_status_and_explicit_approval(self):
        response = qa_status("fixture","qa")
        self.assertTrue(json.loads(response.body)["ready_for_manual_validation"])
        payload = {"operation_id":"operation_0001","commit":"b"*40,"approved":True}
        self.assertEqual(qa_approve("fixture","qa",payload,None).status_code,403)
        self.assertEqual(qa_approve("fixture","qa",payload,"a"*40).status_code,200)
        self.assertTrue(json.loads(qa_status("fixture","qa").body)["validated"])
        self.assertEqual(qa_approve("fixture","qa",payload,"a"*40).status_code,409)

    def test_disabled_and_wrong_sha(self):
        payload = {"operation_id":"operation_0001","commit":"c"*40,"approved":True}
        self.assertEqual(qa_approve("fixture","qa",payload,"a"*40).status_code,409)
        with patch.dict(os.environ,{"PCC_QA_APPROVAL_API_ENABLED":"0"}):
            self.assertEqual(qa_approve("fixture","qa",payload,"a"*40).status_code,403)

if __name__ == "__main__":
    unittest.main()
