import tempfile
import unittest
from pathlib import Path

from default_deployer.filesystem_inspection import (
    InspectionError, inspect_recovery_filesystem,
)
from default_deployer.core import ConfigError


class FilesystemInspectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.destination = root / "destination"
        self.destination.mkdir()
        (self.destination / "data").mkdir()
        (self.destination / "app.txt").write_text("original")
        self.stage = root / "stage"
        self.backup = root / "backup"

    def inspect(self):
        return inspect_recovery_filesystem(
            self.destination, self.stage, self.backup, ["data"])

    def test_read_only_and_missing_paths(self):
        before = (self.destination / "app.txt").read_text()
        result = self.inspect()
        self.assertTrue(result["persistence_present"]["data"])
        self.assertFalse(result["stage"]["exists"])
        self.assertFalse(result["backup"]["exists"])
        self.assertFalse(result["runtime_verified"])
        self.assertFalse(result["automatic_actions_allowed"])
        self.assertEqual((self.destination / "app.txt").read_text(), before)

    def test_symlink_entry_rejected(self):
        (self.destination / "link").symlink_to(self.destination / "app.txt")
        with self.assertRaises(InspectionError):
            self.inspect()

    def test_symlink_ancestor_rejected(self):
        alias = self.destination.parent / "alias"
        alias.symlink_to(self.destination, target_is_directory=True)
        with self.assertRaises(InspectionError):
            inspect_recovery_filesystem(alias, self.stage, self.backup, ["data"])

    def test_overlap_rejected(self):
        with self.assertRaises(ConfigError):
            inspect_recovery_filesystem(self.destination, self.destination / "stage",
                                        self.backup, ["data"])

    def test_persistence_missing_reported(self):
        (self.destination / "data").rmdir()
        self.assertFalse(self.inspect()["persistence_present"]["data"])

    def test_stage_and_backup_inventory(self):
        self.stage.mkdir()
        self.backup.mkdir()
        (self.backup / "previous.txt").write_text("old")
        result = self.inspect()
        self.assertEqual(result["backup"]["entries"], ["previous.txt"])
        self.assertEqual(result["stage"]["entries"], [])

if __name__ == "__main__":
    unittest.main()
