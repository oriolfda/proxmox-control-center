import os
import unittest
from unittest.mock import patch
from app.orchestration.qa_api import qa_deploy_test

class VerifiedDeployGatingTests(unittest.TestCase):
    def test_disabled_no_git_execution(self):
        with patch.dict(os.environ, {"PCC_QA_TEST_DEPLOY_API_ENABLED":"0",
                                      "PCC_QA_APPROVAL_TOKEN":"a"*40}):
            with patch("default_deployer.prepare.prepare") as prepare:
                result=qa_deploy_test("test-app","test-qa",{
                    "operation_id":"operation_0001","commit":"a"*40,"confirmed":True},"a"*40)
                self.assertEqual(result.status_code,403)
                prepare.assert_not_called()

    def test_wrong_token_no_git_execution(self):
        with patch.dict(os.environ, {"PCC_QA_TEST_DEPLOY_API_ENABLED":"1",
                                      "PCC_QA_APPROVAL_TOKEN":"a"*40}):
            with patch("default_deployer.prepare.prepare") as prepare:
                result=qa_deploy_test("test-app","test-qa",{
                    "operation_id":"operation_0001","commit":"a"*40,"confirmed":True},"bad")
                self.assertEqual(result.status_code,403)
                prepare.assert_not_called()

if __name__=="__main__":
    unittest.main()
