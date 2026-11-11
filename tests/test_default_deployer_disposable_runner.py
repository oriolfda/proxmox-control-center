import tempfile
import unittest
from pathlib import Path

from default_deployer.disposable_runner import DisposableProcessRunner
from default_deployer.recovery import assess_recovery
from default_deployer.test_coordinator import run_disposable_operation
from default_deployer.transaction import TransactionError


class RealFixtureIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = self.root / "state"
        self.state.mkdir(mode=0o700)
        self.dest = self.root / "app"
        self.dest.mkdir()
        (self.dest / "data").mkdir()
        (self.dest / "data" / "user.db").write_text("persistent")
        (self.dest / "version.txt").write_text("v1")
        (self.dest / "healthcheck.sh").write_text("#!/bin/sh\nexit 0\n")
        self.runner = DisposableProcessRunner(self.root)

    def deploy(self, health):
        source = self.root / "source"
        source.mkdir()
        (source / "version.txt").write_text("v2")
        (source / "healthcheck.sh").write_text("#!/bin/sh\nexit " + str(health) + "\n")
        return run_disposable_operation(
            self.state, "fixture", "qa", "operation_0001", "a" * 40,
            source, self.dest, ["data"], self.runner, execute=True)

    def test_successful_real_healthcheck(self):
        result = self.deploy(0)
        self.assertEqual(result.state, "deployed")
        self.assertEqual((self.dest / "version.txt").read_text(), "v2")
        self.assertEqual((self.dest / "data" / "user.db").read_text(), "persistent")
        self.assertEqual(assess_recovery(self.state, "fixture", "qa")["last_state"], "healthy")

    def test_failed_healthcheck_restores_previous_files(self):
        with self.assertRaises(TransactionError):
            self.deploy(1)
        self.assertEqual((self.dest / "version.txt").read_text(), "v1")
        self.assertEqual((self.dest / "data" / "user.db").read_text(), "persistent")
        self.assertEqual(assess_recovery(self.state, "fixture", "qa")["last_state"], "rolled_back")

    def test_outside_disposable_root_refused(self):
        with tempfile.TemporaryDirectory() as other:
            with self.assertRaises(TransactionError):
                self.runner.health(Path(other))

if __name__ == "__main__":
    unittest.main()
