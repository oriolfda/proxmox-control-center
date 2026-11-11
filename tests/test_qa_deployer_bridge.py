import tempfile
import unittest
from pathlib import Path
from app.orchestration.qa_deployer_bridge import QABridge
from app.orchestration.qa_approval_store import read_qa_approval
from default_deployer.core import ConfigError
from default_deployer.recovery import RecoveryError

class Runner:
    def stop(self, path): return True
    def start(self, path): return True
    def health(self, path): return True

class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.state = root / "state"
        self.state.mkdir(mode=0o700)
        source = root / "source"
        source.mkdir()
        (source / "app.txt").write_text("new")
        dest = root / "dest"
        dest.mkdir()
        (dest / "data").mkdir()
        (dest / "app.txt").write_text("old")
        self.args = (self.state, "fixture", "qa", source, dest, ["data"], Runner())
        self.bridge = QABridge(*self.args)

    def test_deploy_status_manual_validation_and_restart(self):
        self.assertFalse(self.bridge.status()["ready_for_manual_validation"])
        result = self.bridge.deploy("operation_0001", "a" * 40, execute=True)
        self.assertEqual(result.state, "deployed")
        fresh = QABridge(*self.args)
        self.assertTrue(fresh.status()["ready_for_manual_validation"])
        with self.assertRaises(ConfigError):
            fresh.validate("operation_0001", "a" * 40)
        with self.assertRaises(ConfigError):
            fresh.validate("operation_0001", "b" * 40, approved=True)
        self.assertTrue(fresh.validate("operation_0001", "a" * 40, approved=True).validated)
        self.assertTrue(QABridge(*self.args).status()["deployment"].validated)
        self.assertFalse(QABridge(*self.args).status()["ready_for_manual_validation"])
        with self.assertRaises(ConfigError):
            fresh.validate("operation_0001", "a" * 40, approved=True)

    def test_explicit_execution_required(self):
        from default_deployer.transaction import TransactionError
        with self.assertRaises(TransactionError):
            self.bridge.deploy("operation_0001", "a" * 40)

    def test_tampered_approval_fails_closed(self):
        self.bridge.deploy("operation_0001", "a" * 40, execute=True)
        self.bridge.validate("operation_0001", "a" * 40, approved=True)
        path = self.state / "fixture--qa--operation_0001.qa-approved.json"
        path.write_text('{"approved":true}')
        with self.assertRaises(RecoveryError):
            QABridge(*self.args).status()

if __name__ == "__main__":
    unittest.main()
