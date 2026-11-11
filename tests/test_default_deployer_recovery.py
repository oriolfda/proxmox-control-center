import tempfile
import unittest
from pathlib import Path
from default_deployer.recovery import (
    RecoveryError, append_operation_event, assess_recovery,
)

SHA = "a" * 40
OP1 = "operation_0001"
OP2 = "operation_0002"

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "state"
        self.root.mkdir(mode=0o700)

    def add(self, op, state, sha=SHA):
        return append_operation_event(self.root, "example", "qa", op, sha, state)

    def status(self):
        return assess_recovery(self.root, "example", "qa")

    def test_empty(self):
        self.assertFalse(self.status()["requires_manual_recovery"])

    def test_incomplete_detected(self):
        self.add(OP1, "started")
        self.add(OP1, "staged")
        self.assertEqual(self.status()["pending_operation_ids"], [OP1])

    def test_sequential_operations(self):
        for state in ("started", "staged", "stopped", "installed", "healthy"):
            self.add(OP1, state)
        self.add(OP2, "started")
        self.add(OP2, "failed")
        self.assertEqual(self.status()["operations"], 2)
        self.assertFalse(self.status()["requires_manual_recovery"])

    def test_parallel_refused(self):
        self.add(OP1, "started")
        with self.assertRaises(RecoveryError):
            self.add(OP2, "started")

    def test_duplicate_transition_refused(self):
        self.add(OP1, "started")
        with self.assertRaises(RecoveryError):
            self.add(OP1, "started")

    def test_commit_switch_refused(self):
        self.add(OP1, "started")
        with self.assertRaises(RecoveryError):
            self.add(OP1, "staged", "b" * 40)

    def test_corruption_fails_closed(self):
        path = self.root / "example--qa.operations.jsonl"
        path.write_text("not-json")
        with self.assertRaises(RecoveryError):
            self.status()

    def test_symlink_refused(self):
        path = self.root / "example--qa.operations.jsonl"
        path.symlink_to(self.root / "other")
        with self.assertRaises(RecoveryError):
            self.status()

    def test_recovery_state(self):
        for state in ("started", "staged", "stopped", "needs_recovery"):
            self.add(OP1, state)
        self.assertTrue(self.status()["requires_manual_recovery"])
        self.add(OP1, "rollback_started")
        self.add(OP1, "rolled_back")
        self.assertFalse(self.status()["requires_manual_recovery"])

if __name__ == "__main__":
    unittest.main()
