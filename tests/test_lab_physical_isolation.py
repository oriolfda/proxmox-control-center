from copy import deepcopy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from default_deployer.core import ConfigError
from default_deployer.lab_registration import LAB_ID, verify_physical_isolation, prepare_registration_preview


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

    def test_preview_requires_both_checks_and_never_registers(self):
        before = deepcopy(self.active)
        paths = sorted(self.root.rglob("*"))
        preview = prepare_registration_preview(self.active)
        self.assertEqual(preview["physical_isolation"], "verified")
        self.assertTrue(preview["requires_explicit_authorization"])
        for flag in ("registered", "deployable", "registration_enabled"):
            self.assertFalse(preview[flag])
        self.assertEqual(self.active, before)
        self.assertEqual(sorted(self.root.rglob("*")), paths)

    def test_preview_rejects_missing_sandbox(self):
        (self.root / "runtime").rmdir()
        with self.assertRaises(ConfigError):
            prepare_registration_preview(self.active)

    def test_preview_rejects_conflicting_configuration(self):
        self.active["targets"][0]["deployment_root"] = str(self.root)
        with self.assertRaises(ConfigError):
            prepare_registration_preview(self.active)

    def test_mount_at_or_inside_sandbox(self):
        for point in (self.root, self.root / "runtime", self.root / "runtime" / "nested"):
            with self.subTest(point=point), patch(
                "default_deployer.lab_registration._mount_points", return_value=[Path("/"), point]
            ), self.assertRaises(ConfigError):
                verify_physical_isolation(self.active)

    def test_mount_information_unavailable(self):
        with patch("default_deployer.lab_registration._mount_points",
                   side_effect=OSError("unavailable")), self.assertRaises(ConfigError):
            verify_physical_isolation(self.active)

    def test_group_or_world_writable_sandbox(self):
        path = self.root / "runtime"
        for mode in (0o770, 0o707):
            path.chmod(mode)
            with self.subTest(mode=mode), self.assertRaises(ConfigError):
                verify_physical_isolation(self.active)
        path.chmod(0o700)

    def test_wrong_owner(self):
        import os
        with patch("default_deployer.lab_registration.os.geteuid",
                   return_value=os.geteuid() + 1), self.assertRaises(ConfigError):
            verify_physical_isolation(self.active)

    def test_mountinfo_decodes_escaped_paths(self):
        from default_deployer.lab_registration import _mount_points
        line = r"42 21 0:32 /source /tmp/lab\040space rw - ext4 /dev/test rw"
        with patch("default_deployer.lab_registration.Path.read_text", return_value=line):
            self.assertEqual(_mount_points(), [Path("/tmp/lab space")])
