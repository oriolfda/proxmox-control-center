import tempfile
import unittest
from pathlib import Path
from app.orchestration.qa_deployer_bridge import QABridge
from default_deployer.core import ConfigError

class Runner:
    def stop(self, path): return True
    def start(self, path): return True
    def health(self, path): return True

class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        state = root / "state"
        state.mkdir(mode=0o700)
        source = root / "source"
        source.mkdir()
        (source / "app.txt").write_text("new")
        dest = root / "dest"
        dest.mkdir()
        (dest / "data").mkdir()
        (dest / "app.txt").write_text("old")
        self.bridge = QABridge(state, "fixture", "qa", source, dest, ["data"], Runner())

    def test_deploy_status_and_manual_validation(self):
        self.assertFalse(self.bridge.status()["ready_for_manual_validation"])
        result = self.bridge.deploy("operation_0001", "a" * 40, execute=True)
        self.assertEqual(result.state, "deployed")
        self.assertTrue(self.bridge.status()["ready_for_manual_validation"])
        with self.assertRaises(ConfigError):
            self.bridge.validate("operation_0001", "a" * 40)
        with self.assertRaises(ConfigError):
            self.bridge.validate("operation_0001", "b" * 40, approved=True)
        self.assertTrue(self.bridge.validate("operation_0001", "a" * 40, approved=True).validated)

    def test_explicit_execution_required(self):
        from default_deployer.transaction import TransactionError
        with self.assertRaises(TransactionError):
            self.bridge.deploy("operation_0001", "a" * 40)

if __name__ == "__main__":
    unittest.main()
