import os
import unittest
from unittest.mock import patch
from app.orchestration.qa_api import qa_deploy_test

class TestDeployApi(unittest.TestCase):
    def test_disabled_by_default(self):
        with patch.dict(os.environ, {"PCC_QA_TEST_DEPLOY_API_ENABLED":"0",
                                      "PCC_QA_APPROVAL_TOKEN":"a"*40}):
            response=qa_deploy_test("test-app","test-qa",{
                "operation_id":"op-123","commit":"b"*40,"confirmed":True},"a"*40)
            self.assertEqual(response.status_code,403)

    def test_wrong_token(self):
        with patch.dict(os.environ, {"PCC_QA_TEST_DEPLOY_API_ENABLED":"1",
                                      "PCC_QA_APPROVAL_TOKEN":"a"*40}):
            response=qa_deploy_test("test-app","test-qa",{
                "operation_id":"op-123","commit":"b"*40,"confirmed":True},"wrong")
            self.assertEqual(response.status_code,403)

if __name__=="__main__":
    unittest.main()
