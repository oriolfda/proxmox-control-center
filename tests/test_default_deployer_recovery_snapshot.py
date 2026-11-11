import tempfile
import unittest
from pathlib import Path

from default_deployer.recovery import RecoveryError, append_operation_event
from default_deployer.operation_paths import record_operation_paths_locked
from default_deployer.recovery_snapshot import inspect_locked_recovery
from default_deployer.safety import binding_lock


class LockedRecoverySnapshotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.root = base / "state"
        self.root.mkdir(mode=0o700)
        self.destination = base / "destination"
        self.destination.mkdir()
        (self.destination / "data").mkdir()
        self.stage = base / "stage"
        self.backup = base / "backup"

    def inspect(self):
        return inspect_locked_recovery(self.root, "example", "qa", ["data"])

    def start(self, manifest=True):
        append_operation_event(self.root, "example", "qa",
                               "operation_0001", "a" * 40, "started")
        if manifest:
            with binding_lock(self.root, "example", "qa"):
                record_operation_paths_locked(self.root, "example", "qa",
                    "operation_0001", "a" * 40,
                    self.destination, self.stage, self.backup)

    def test_empty(self):
        self.assertEqual(self.inspect()["reason"], "no_pending_operation")

    def test_missing_manifest(self):
        self.start(False)
        self.assertEqual(self.inspect()["reason"], "missing_operation_manifest")

    def test_valid_snapshot(self):
        self.start()
        result = self.inspect()
        self.assertTrue(result["consistent_binding_snapshot"])
        self.assertFalse(result["external_mutations_excluded"])
        self.assertFalse(result["automatic_actions_allowed"])
        self.assertEqual(result["manifest"]["commit"], "a" * 40)
        self.assertEqual(result["reason"], "manual_runtime_and_content_verification_required")

    def test_missing_persistence(self):
        self.start()
        (self.destination / "data").rmdir()
        self.assertEqual(self.inspect()["reason"], "persistence_missing")

    def test_symlink_refused(self):
        self.start()
        (self.destination / "bad").symlink_to(self.stage)
        self.assertEqual(self.inspect()["reason"], "unsafe_or_unreadable_filesystem")

    def test_corrupt_manifest_fails_closed(self):
        self.start()
        manifest = self.root / "example--qa--operation_0001.paths.json"
        manifest.write_text("{}")
        with self.assertRaises(RecoveryError):
            self.inspect()


if __name__ == "__main__":
    unittest.main()
