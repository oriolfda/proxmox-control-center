import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from default_deployer.core import ConfigError
from default_deployer.lab_registration import LAB_ID, verify_physical_isolation


class PhysicalIsolationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.root = base / "lab"
        self.other = base / "other"
        for path in (self.root / "deployments", self.root / "runtime",
                     self.other / "deployments", self.other / "runtime"):
            path.mkdir(parents=True)
        self.active = {"schema_version": 1, "targets": [{
            "id": "other", "environment": "test",
            "deployment_root": str(self.other / "deployments"),
            "runtime_root": str(self.other / "runtime"),
        }], "projects": []}
        mock = patch("default_deployer.lab_registration.ROOT", self.root)
        mock.start()
        self.addCleanup(mock.stop)

    def test_isolated_directories(self):
        before = sorted(self.root.rglob("*"))
        self.assertEqual(verify_physical_isolation(self.active),
                         {"verified": True, "registered": False, "deployable": False})
        self.assertEqual(sorted(self.root.rglob("*")), before)

    def test_lab_symlink(self):
        path = self.root / "deployments"
        path.rmdir()
        path.symlink_to(self.other / "deployments", target_is_directory=True)
        with self.assertRaises(ConfigError):
            verify_physical_isolation(self.active)

    def test_existing_target_symlink(self):
        path = self.other / "runtime"
        path.rmdir()
        path.symlink_to(self.root / "runtime", target_is_directory=True)
        with self.assertRaises(ConfigError):
            verify_physical_isolation(self.active)

    def test_missing_directory(self):
        (self.root / "runtime").rmdir()
        with self.assertRaises(ConfigError):
            verify_physical_isolation(self.active)

    def test_existing_destination(self):
        (self.root / "deployments" / LAB_ID).mkdir()
        with self.assertRaises(ConfigError):
            verify_physical_isolation(self.active)

    def test_dangling_destination_symlink(self):
        (self.root / "runtime" / LAB_ID).symlink_to(self.other / "missing")
        with self.assertRaises(ConfigError):
            verify_physical_isolation(self.active)
