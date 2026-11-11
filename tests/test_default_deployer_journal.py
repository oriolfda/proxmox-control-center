import tempfile
import unittest
from pathlib import Path
from default_deployer.journal import JournalError, append_event, journal_status

SHA = "a" * 40

class JournalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "state"
        self.root.mkdir(mode=0o700)

    def append(self, state):
        return append_event(self.root, "example", "qa", SHA, state)

    def test_happy_path(self):
        for state in ("started", "staged", "stopped", "installed", "healthy"):
            self.append(state)
        self.assertEqual(journal_status(self.root, "example", "qa"),
                         {"state": "healthy", "needs_recovery": False, "events": 5})

    def test_incomplete_requires_recovery(self):
        self.append("started")
        self.append("staged")
        self.assertTrue(journal_status(self.root, "example", "qa")["needs_recovery"])

    def test_reject_out_of_order(self):
        with self.assertRaises(JournalError):
            self.append("installed")

    def test_reject_second_transaction(self):
        self.append("started")
        self.append("failed")
        with self.assertRaises(JournalError):
            self.append("started")

    def test_corrupt_journal_fails_closed(self):
        (self.root / "example--qa.journal.jsonl").write_text("{bad json")
        with self.assertRaises(JournalError):
            self.append("started")

    def test_rollback(self):
        for state in ("started", "staged", "stopped", "rollback_started", "rolled_back"):
            self.append(state)
        self.assertFalse(journal_status(self.root, "example", "qa")["needs_recovery"])

if __name__ == "__main__":
    unittest.main()
