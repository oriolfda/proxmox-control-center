import tempfile
import unittest
from pathlib import Path

from default_deployer.recovery import append_operation_event, inspect_recovery_plan, RecoveryError

SHA = "a" * 40
OP = "operation_0001"

class RecoveryPlanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "state"
        self.root.mkdir(mode=0o700)

    def event(self, state):
        append_operation_event(self.root, "example", "qa", OP, SHA, state)

    def plan(self):
        return inspect_recovery_plan(self.root, "example", "qa")

    def test_empty_has_no_recovery(self):
        result = self.plan()
        self.assertFalse(result["requires_manual_recovery"])
        self.assertFalse(result["automatic_actions_allowed"])

    def test_staging_inspection(self):
        self.event("started")
        self.event("staged")
        self.assertEqual(self.plan()["action"], "inspect_staging_and_destination")

    def test_installed_requires_manual_runtime_inspection(self):
        for state in ("started", "staged", "stopped", "installed"):
            self.event(state)
        result = self.plan()
        self.assertEqual(result["action"], "inspect_destination_backup_and_runtime")
        self.assertEqual(result["commit"], SHA)
        self.assertFalse(result["automatic_actions_allowed"])

    def test_rollback_needs_manual_inspection(self):
        for state in ("started", "staged", "stopped", "rollback_started"):
            self.event(state)
        self.assertEqual(self.plan()["action"], "inspect_rollback_and_runtime")

    def test_terminal_has_no_recovery(self):
        for state in ("started", "staged", "stopped", "installed", "healthy"):
            self.event(state)
        self.assertFalse(self.plan()["requires_manual_recovery"])

    def test_corruption_refused(self):
        (self.root / "example--qa.operations.jsonl").write_text("invalid")
        with self.assertRaises(RecoveryError):
            self.plan()

if __name__ == "__main__":
    unittest.main()
