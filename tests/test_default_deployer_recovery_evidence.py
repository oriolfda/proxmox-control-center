import tempfile
import unittest
from pathlib import Path

from default_deployer.recovery import append_operation_event
from default_deployer.operation_paths import record_operation_paths_locked
from default_deployer.safety import binding_lock
from default_deployer.recovery_evidence import inspect_recovery_evidence


class RecoveryEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.state = base / "state"
        self.state.mkdir(mode=0o700)
        self.dest = base / "dest"
        self.dest.mkdir()
        (self.dest / "data").mkdir()
        self.stage = base / "stage"
        self.backup = base / "backup"

    def inspect(self):
        return inspect_recovery_evidence(self.state, "example", "qa", ["data"])

    def start(self, with_manifest=True):
        append_operation_event(self.state, "example", "qa",
                               "operation_0001", "a" * 40, "started")
        if with_manifest:
            with binding_lock(self.state, "example", "qa"):
                record_operation_paths_locked(self.state, "example", "qa",
                    "operation_0001", "a" * 40, self.dest, self.stage, self.backup)

    def test_no_pending_operation(self):
        result = self.inspect()
        self.assertFalse(result["requires_manual_recovery"])
        self.assertFalse(result["automatic_actions_allowed"])

    def test_missing_manifest_fails_closed(self):
        self.start(with_manifest=False)
        result = self.inspect()
        self.assertEqual(result["reason"], "missing_operation_manifest")
        self.assertFalse(result["evidence_complete"])

    def test_correlated_evidence_still_requires_manual_verification(self):
        self.start()
        result = self.inspect()
        self.assertEqual(result["reason"], "manual_runtime_and_content_verification_required")
        self.assertTrue(result["filesystem"]["persistence_present"]["data"])
        self.assertFalse(result["automatic_actions_allowed"])
        self.assertFalse(result["consistent_snapshot"])

    def test_missing_persistence_is_reported(self):
        self.start()
        (self.dest / "data").rmdir()
        self.assertEqual(self.inspect()["reason"], "persistence_missing")

    def test_missing_destination_is_reported(self):
        self.start()
        (self.dest / "data").rmdir()
        self.dest.rmdir()
        self.assertEqual(self.inspect()["reason"], "destination_missing")

    def test_symlink_is_not_followed(self):
        self.start()
        (self.dest / "bad").symlink_to(self.backup)
        self.assertEqual(self.inspect()["reason"], "unsafe_or_unreadable_filesystem")

if __name__ == "__main__":
    unittest.main()
