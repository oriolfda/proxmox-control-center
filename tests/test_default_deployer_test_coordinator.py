import tempfile
import fcntl
import os
import unittest
from pathlib import Path

from default_deployer.recovery import assess_recovery
from default_deployer.test_coordinator import run_disposable_operation
from default_deployer.transaction import TransactionError


class Runner:
    def __init__(self, healthy=True):
        self.healthy = healthy
    def stop(self, path):
        return True
    def start(self, path):
        return True
    def health(self, path):
        return self.healthy


class CoordinatorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.state = root / "state"
        self.state.mkdir(mode=0o700)
        self.source = root / "source"
        self.source.mkdir()
        (self.source / "new.txt").write_text("new")
        self.dest = root / "dest"
        self.dest.mkdir()
        (self.dest / "old.txt").write_text("old")
        (self.dest / "data").mkdir()

    def run_op(self, runner, **kwargs):
        return run_disposable_operation(
            self.state, "example", "qa", "operation_0001", "a" * 40,
            self.source, self.dest, ["data"], runner, **kwargs)

    def test_lock_held_during_runner_calls(self):
        state = self.state
        class LockCheckingRunner(Runner):
            def stop(self, path):
                fd = os.open(state / "example--qa.lock", os.O_RDWR)
                try:
                    try:
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        return True
                    raise AssertionError("Transaction lock was released during stop")
                finally:
                    os.close(fd)
        self.run_op(LockCheckingRunner(), execute=True)

    def test_unfinished_operation_blocks_next_run(self):
        with self.assertRaises(TransactionError):
            self.run_op(Runner(healthy=False), execute=True)
        from default_deployer.recovery import RecoveryError
        with self.assertRaises(RecoveryError):
            run_disposable_operation(
                self.state, "example", "qa", "operation_0002", "b" * 40,
                self.source, self.dest, ["data"], Runner(), execute=True)

    def test_opt_in_does_not_create_operation(self):
        with self.assertRaises(TransactionError):
            self.run_op(Runner())
        self.assertEqual(assess_recovery(self.state, "example", "qa")["operations"], 0)

    def test_success_journal_and_data(self):
        result = self.run_op(Runner(), execute=True)
        self.assertEqual(result.state, "deployed")
        self.assertTrue((self.dest / "new.txt").exists())
        self.assertTrue((self.dest / "data").is_dir())
        status = assess_recovery(self.state, "example", "qa")
        self.assertEqual(status["last_state"], "healthy")
        self.assertFalse(status["requires_manual_recovery"])

    def test_failed_health_requires_manual_recovery_if_rollback_unhealthy(self):
        with self.assertRaises(TransactionError):
            self.run_op(Runner(healthy=False), execute=True)
        status = assess_recovery(self.state, "example", "qa")
        self.assertTrue(status["requires_manual_recovery"])
        self.assertEqual(status["last_state"], "rollback_started")

if __name__ == "__main__":
    unittest.main()
