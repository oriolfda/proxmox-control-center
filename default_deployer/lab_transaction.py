"""Offline transaction prototype. Not connected to PCC API or deployment."""
import fcntl
import hashlib
import json
import os
import stat
import tempfile
from pathlib import Path

from .core import ConfigError, parse_config
from .lab_registration import prepare_registration_preview


def digest(data):
    return hashlib.sha256(data).hexdigest()


def _read(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise ConfigError("Unsafe transaction file")
        return stream.read()


def _sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _atomic_write(path, data, *, exclusive=False):
    fd, name = tempfile.mkstemp(prefix=".lab-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if exclusive:
            os.link(name, path)
        else:
            os.replace(name, path)
        _sync_dir(path.parent)
    finally:
        Path(name).unlink(missing_ok=True)


def _transaction(directory, expected_digest, *, restore_digest=None, sandbox_root=None):
    """Exercise transaction only in a caller-owned private temporary workspace."""
    root = Path(directory)
    info = root.lstat()
    if not root.is_absolute() or root.resolve() != root or not stat.S_ISDIR(info.st_mode):
        raise ConfigError("Unsafe workspace")
    if info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise ConfigError("Workspace must be private")
    identity = (info.st_dev, info.st_ino)
    def check_workspace():
        current = root.lstat()
        if (current.st_dev, current.st_ino) != identity or root.resolve() != root:
            raise ConfigError("Workspace replaced")
    # Deliberately fixed fixture filenames; no active configuration path accepted.
    config = root / "fixture.json"
    backup = root / "fixture.backup.json"
    lock = root / "fixture.lock"
    fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise ConfigError("Unsafe transaction lock")
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check_workspace()
        original = _read(config)
        if digest(original) != expected_digest:
            raise ConfigError("Stale configuration")
        if restore_digest is not None:
            previous = _read(backup)
            if digest(previous) != restore_digest:
                raise ConfigError("Backup digest mismatch")
            parse_config(json.loads(previous))
            if _read(config) != original:
                raise ConfigError("Configuration changed during recovery")
            check_workspace()
            _atomic_write(config, previous)
            return {"fixture_restored": True, "registered": False, "deployable": False}
        preview = (prepare_registration_preview(json.loads(original)) if sandbox_root is None
                   else prepare_registration_preview(json.loads(original), sandbox_root=sandbox_root))
        candidate = preview["candidate"]
        parse_config(candidate)
        payload = (json.dumps(candidate, indent=2) + "\n").encode()
        check_workspace()
        _atomic_write(backup, original, exclusive=True)
        if _read(config) != original:
            raise ConfigError("Configuration changed during preparation")
        check_workspace()
        _atomic_write(config, payload)
        return {"fixture_updated": True, "registered": False, "deployable": False,
                "backup_digest": digest(original), "candidate_digest": digest(payload)}
    finally:
        os.close(fd)


def exercise_registration(directory, expected_digest, *, sandbox_root=None):
    return _transaction(directory, expected_digest, sandbox_root=sandbox_root)


def exercise_recovery(directory, expected_digest, backup_digest):
    return _transaction(directory, expected_digest, restore_digest=backup_digest)


def simulate_transaction():
    """Use only internally allocated synthetic fixtures; no active configuration."""
    with tempfile.TemporaryDirectory(prefix="pcc-lab-") as directory:
        root = Path(directory).resolve()
        sandbox = root / "sandbox"
        for name in ("deployments", "runtime"):
            (sandbox / name).mkdir(parents=True, mode=0o700)
        config = root / "fixture.json"
        original = b'{"schema_version":1,"targets":[],"projects":[]}'
        _atomic_write(config, original, exclusive=True)
        result = exercise_registration(root, digest(original), sandbox_root=sandbox)
        if _read(root / "fixture.backup.json") != original:
            raise ConfigError("Fixture backup mismatch")
        if digest(_read(config)) != result["candidate_digest"]:
            raise ConfigError("Fixture candidate mismatch")
        exercise_recovery(root, result["candidate_digest"], result["backup_digest"])
        if _read(config) != original:
            raise ConfigError("Fixture recovery mismatch")
    return {"status": "succeeded", "mode": "synthetic_transaction",
            "steps": ["candidate_validated", "temporary_isolation_verified",
                      "backup_verified", "atomic_registration_verified",
                      "recovery_verified", "cleanup_completed"],
            "restored_exactly": True, "registered": False, "deployable": False,
            "registration_enabled": False, "physical_isolation_checked": False,
            "temporary_isolation_checked": True, "filesystem_transaction_checked": True}
