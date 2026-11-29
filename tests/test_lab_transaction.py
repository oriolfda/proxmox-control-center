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
