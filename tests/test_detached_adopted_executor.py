import unittest
from unittest.mock import patch
from app.adopted_deploy import launch_remote_transaction, remote_transaction_result

class DetachedExecutorTests(unittest.TestCase):
    @patch("app.adopted_deploy.run")
    def test_worker_is_detached_and_input_uploaded_before_launch(self, run):
        directory=launch_remote_transaction({}, "/run/lock/test.lock", ["pcc-deploy","/opt/test"], b"bundle")
        self.assertTrue(directory.startswith("/tmp/pcc-deploy-"))
        self.assertEqual(run.call_count,5)
        command=run.call_args.args[1]
        self.assertIn("nohup setsid",command)
        self.assertIn("</dev/null",command)
    def test_invalid_operation_path_rejected(self):
        with self.assertRaises(ValueError):
            remote_transaction_result({}, "/etc")
