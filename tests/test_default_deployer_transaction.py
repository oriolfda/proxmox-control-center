import tempfile
import unittest
from pathlib import Path
from default_deployer.transaction import TransactionError, install_test_snapshot

class Runner:
    def __init__(self, health=True):
        self.calls = []
        self.healthy = health
    def stop(self, path):
        self.calls.append("stop")
    def start(self, path):
        self.calls.append("start")
        return True
    def health(self, path):
        self.calls.append("health")
        return self.healthy

class TransactionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.source = base / "source"
        self.dest = base / "dest"
        self.source.mkdir()
        self.dest.mkdir()
        (self.source / "version").write_text("new")
        (self.dest / "version").write_text("old")
        (self.dest / "data").mkdir()
        (self.dest / "data" / "keep").write_text("precious")

    def test_no_execution_by_default(self):
        with self.assertRaises(TransactionError):
            install_test_snapshot(self.source, self.dest, ["data"], Runner())
        self.assertEqual((self.dest / "version").read_text(), "old")

    def test_success_preserves_data(self):
        result = install_test_snapshot(self.source, self.dest, ["data"], Runner(), execute=True)
        self.assertEqual(result.state, "deployed")
        self.assertEqual((self.dest / "version").read_text(), "new")
        self.assertEqual((self.dest / "data" / "keep").read_text(), "precious")

    def test_health_failure_restores_old_version(self):
        class FailNew(Runner):
            def health(self, path):
                self.calls.append("health")
                return (path / "version").read_text() == "old"
        with self.assertRaisesRegex(TransactionError, "previous version restored"):
            install_test_snapshot(self.source, self.dest, ["data"], FailNew(), execute=True)
        self.assertEqual((self.dest / "version").read_text(), "old")
        self.assertEqual((self.dest / "data" / "keep").read_text(), "precious")

    def test_reject_source_persistence(self):
        (self.source / "data").mkdir()
        with self.assertRaises(TransactionError):
            install_test_snapshot(self.source, self.dest, ["data"], Runner(), execute=True)

    def test_reject_symlink(self):
        (self.source / "link").symlink_to(self.dest)
        with self.assertRaises(TransactionError):
            install_test_snapshot(self.source, self.dest, ["data"], Runner(), execute=True)

    def test_reject_missing_persistence(self):
        with self.assertRaises(TransactionError):
            install_test_snapshot(self.source, self.dest, ["missing"], Runner(), execute=True)

    def test_reject_nested_symlink(self):
        nested = self.source / "nested"
        nested.mkdir()
        (nested / "link").symlink_to(self.dest)
        with self.assertRaises(TransactionError):
            install_test_snapshot(self.source, self.dest, ["data"], Runner(), execute=True)

if __name__ == "__main__":
    unittest.main()
