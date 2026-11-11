import tempfile
import unittest
from pathlib import Path

from default_deployer.operation_paths import inspect_operation_paths
from default_deployer.test_coordinator import run_disposable_operation
from default_deployer.recovery import RecoveryError


class Runner:
    def stop(self, path): return True
    def start(self, path): return True
    def health(self, path): return True


class OperationPathsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.state = base / "state"
        self.state.mkdir(mode=0o700)
        self.source = base / "source"
        self.source.mkdir()
        (self.source / "app").write_text("new")
        self.destination = base / "destination"
        self.destination.mkdir()
        (self.destination / "data").mkdir()
        (self.destination / "old").write_text("old")

    def test_manifest_bound_to_operation(self):
        run_disposable_operation(self.state, "example", "qa", "operation_0001",
                                 "a" * 40, self.source, self.destination,
                                 ["data"], Runner(), execute=True)
        info = inspect_operation_paths(self.state, "example", "qa", "operation_0001")
        self.assertTrue(info["manifest_present"])
        self.assertEqual(info["destination"], str(self.destination))
        self.assertEqual(info["commit"], "a" * 40)
        self.assertFalse(info["automatic_actions_allowed"])

    def test_unknown_operation_refused(self):
        with self.assertRaises(RecoveryError):
            inspect_operation_paths(self.state, "example", "qa", "operation_0001")

    def test_missing_manifest_is_explicit(self):
        from default_deployer.recovery import append_operation_event
        append_operation_event(self.state, "example", "qa", "operation_0001", "a" * 40, "started")
        self.assertFalse(inspect_operation_paths(self.state, "example", "qa", "operation_0001")["manifest_present"])

if __name__ == "__main__":
    unittest.main()
