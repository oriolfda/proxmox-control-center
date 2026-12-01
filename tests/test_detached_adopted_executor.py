import unittest
from unittest.mock import patch
from app.adopted_deploy import launch_remote_transaction, remote_transaction_result

class DetachedExecutorTests(unittest.TestCase):
    @patch("app.adopted_deploy.run")
    def test_worker_is_detached_and_input_uploaded_before_launch(self, run):
        directory=launch_remote_transaction({}, "/run/lock/test.lock", ["pcc-deploy","/opt/test"], b"bundle")
        self.assertTrue(directory.startswith("/var/tmp/pcc-deploy-"))
        self.assertEqual(run.call_count,5)
        command=run.call_args.args[1]
        self.assertIn("nohup setsid",command)
        self.assertIn("</dev/null",command)
    def test_invalid_operation_path_rejected(self):
        with self.assertRaises(ValueError):
            remote_transaction_result({}, "/etc")

    @patch("app.adopted_deploy.run")
    def test_record_written_before_launch(self, run):
        def remember(directory):
            self.assertEqual(run.call_count,4)
        launch_remote_transaction({}, "/run/lock/test.lock", ["pcc-deploy","/opt/test"], b"bundle", before_launch=remember)

    @patch("app.adopted_deploy.run")
    def test_status_checks_boot_and_worker(self, run):
        run.return_value="interrupted"
        self.assertEqual(remote_transaction_result({}, "/var/tmp/pcc-deploy-"+"a"*32),"interrupted")
        self.assertIn("boot_id",run.call_args.args[1])

    def test_worker_records_real_pid(self):
        from app.adopted_deploy import REMOTE_WORKER
        self.assertIn('"${BASHPID}"', REMOTE_WORKER)
        self.assertIn("mv started.tmp started", REMOTE_WORKER)
