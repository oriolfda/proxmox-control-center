"""Fail-closed filesystem tests for operation log reads."""
import os
import tempfile
import unittest
from pathlib import Path

from default_deployer.recovery import RecoveryError, assess_recovery, append_operation_event


class JournalFilesystemTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "state"
        self.root.mkdir(mode=0o700)
        self.log = self.root / "example--qa.operations.jsonl"

    def assess(self):
        return assess_recovery(self.root, "example", "qa")

    def test_truncated_record_requires_manual_recovery(self):
        append_operation_event(self.root, "example", "qa", "operation_0001", "a" * 40, "started")
        with self.log.open("ab") as stream:
            stream.write(b'{"operation_id":')
        with self.assertRaises(RecoveryError):
            self.assess()

    def test_missing_newline_fails_closed_even_with_valid_json(self):
        append_operation_event(self.root, "example", "qa", "operation_0001", "a" * 40, "started")
        self.log.write_bytes(self.log.read_bytes().rstrip(b"\n"))
        with self.assertRaises(RecoveryError):
            self.assess()

    def test_symlink_log_refused(self):
        other = self.root / "other"
        other.write_text("{}\n")
        self.log.symlink_to(other)
        with self.assertRaises(RecoveryError):
            self.assess()

    def test_hardlink_log_refused(self):
        append_operation_event(self.root, "example", "qa", "operation_0001", "a" * 40, "started")
        os.link(self.log, self.root / "duplicate")
        with self.assertRaises(RecoveryError):
            self.assess()

    def test_hardlink_log_cannot_be_appended(self):
        append_operation_event(self.root, "example", "qa", "operation_0001", "a" * 40, "started")
        os.link(self.log, self.root / "duplicate")
        before = self.log.read_bytes()
        with self.assertRaises(RecoveryError):
            append_operation_event(self.root, "example", "qa", "operation_0001", "a" * 40, "staged")
        self.assertEqual(self.log.read_bytes(), before)

    def test_new_journal_is_private(self):
        append_operation_event(self.root, "example", "qa", "operation_0001", "a" * 40, "started")
        self.assertEqual(self.log.stat().st_mode & 0o077, 0)

    def test_valid_log_remains_readable(self):
        append_operation_event(self.root, "example", "qa", "operation_0001", "a" * 40, "started")
        self.assertTrue(self.assess()["requires_manual_recovery"])

if __name__ == "__main__":
    unittest.main()
