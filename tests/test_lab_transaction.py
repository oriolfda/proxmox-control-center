import fcntl
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from default_deployer.core import ConfigError
from default_deployer.lab_transaction import digest, exercise_registration, exercise_recovery


class LabTransactionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.config = self.root / "fixture.json"
        self.backup = self.root / "fixture.backup.json"
        self.original = b'{"schema_version":1,"targets":[],"projects":[]}'
        self.config.write_bytes(self.original)
        self.config.chmod(0o600)
        sandbox = self.root / "sandbox"
        for name in ("deployments", "runtime"):
            (sandbox / name).mkdir(parents=True)
        mock = patch("default_deployer.lab_registration.ROOT", sandbox)
        mock.start()
        self.addCleanup(mock.stop)

    def test_registration_and_recovery(self):
        result = exercise_registration(self.root, digest(self.original))
        self.assertFalse(result["registered"])
        self.assertFalse(result["deployable"])
        self.assertEqual(self.backup.read_bytes(), self.original)
        self.assertEqual(len(json.loads(self.config.read_bytes())["projects"]), 1)
        exercise_recovery(self.root, result["candidate_digest"], result["backup_digest"])
        self.assertEqual(self.config.read_bytes(), self.original)

    def test_stale_digest(self):
        with self.assertRaises(ConfigError):
            exercise_registration(self.root, "0" * 64)
        self.assertFalse(self.backup.exists())
        self.assertEqual(self.config.read_bytes(), self.original)

    def test_concurrent_lock(self):
        lock = self.root / "fixture.lock"
        with lock.open("w") as stream:
            lock.chmod(0o600)
            fcntl.flock(stream, fcntl.LOCK_EX)
            with self.assertRaises(BlockingIOError):
                exercise_registration(self.root, digest(self.original))
        self.assertEqual(self.config.read_bytes(), self.original)

    def test_failed_replace_preserves_original_and_backup(self):
        with patch("default_deployer.lab_transaction.os.replace", side_effect=OSError("failure")):
            with self.assertRaises(OSError):
                exercise_registration(self.root, digest(self.original))
        self.assertEqual(self.config.read_bytes(), self.original)
        self.assertEqual(self.backup.read_bytes(), self.original)

    def test_existing_backup_never_overwritten(self):
        self.backup.write_bytes(b"previous")
        with self.assertRaises(FileExistsError):
            exercise_registration(self.root, digest(self.original))
        self.assertEqual(self.backup.read_bytes(), b"previous")
        self.assertEqual(self.config.read_bytes(), self.original)

    def test_corrupt_backup_rejected(self):
        result = exercise_registration(self.root, digest(self.original))
        before = self.config.read_bytes()
        self.backup.write_bytes(b"corrupt")
        with self.assertRaises(ConfigError):
            exercise_recovery(self.root, result["candidate_digest"], result["backup_digest"])
        self.assertEqual(self.config.read_bytes(), before)

    def test_interruption_after_replace_can_recover(self):
        from default_deployer.lab_transaction import _sync_dir
        calls = []
        def interrupt(path):
            calls.append(path)
            if len(calls) == 2:
                raise OSError("interrupted after replacement")
            _sync_dir(path)
        with patch("default_deployer.lab_transaction._sync_dir", side_effect=interrupt):
            with self.assertRaises(OSError):
                exercise_registration(self.root, digest(self.original))
        self.assertEqual(self.backup.read_bytes(), self.original)
        exercise_recovery(self.root, digest(self.config.read_bytes()), digest(self.original))
        self.assertEqual(self.config.read_bytes(), self.original)

    def test_workspace_replacement_detected(self):
        from default_deployer.lab_transaction import prepare_registration_preview
        moved = self.root / "moved"
        def replace_workspace(active):
            result = prepare_registration_preview(active)
            # Simulate changed identity without renaming the CI workspace.
            return result
        original_lstat = Path.lstat
        count = 0
        def changed(path):
            nonlocal count
            info = original_lstat(path)
            if path == self.root:
                count += 1
                if count >= 3:
                    from types import SimpleNamespace
                    return SimpleNamespace(st_dev=info.st_dev, st_ino=info.st_ino+1)
            return info
        with patch.object(Path, "lstat", changed):
            with self.assertRaises(ConfigError):
                exercise_registration(self.root, digest(self.original))
        self.assertEqual(self.config.read_bytes(), self.original)


class LabSimulationIntegrationTests(unittest.TestCase):
    def test_actual_simulation_endpoint_without_mocking(self):
        from app.deployer_capabilities import lab_simulation
        response = lab_simulation()
        self.assertEqual(response.status_code, 200)
        result = json.loads(response.body)
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual(result["mode"], "synthetic_transaction")
        self.assertTrue(result["restored_exactly"])
        self.assertTrue(result["filesystem_transaction_checked"])
        self.assertFalse(result["registered"])
        self.assertEqual(len(result["steps"]), 6)
