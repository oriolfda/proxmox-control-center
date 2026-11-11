"""Shared, fail-closed safety primitives for deployer state and paths."""
import fcntl
import os
from pathlib import Path
import stat
from contextlib import contextmanager
from .core import ConfigError

def safe_state_root(value, *, create=False):
    root = Path(value)
    if not root.is_absolute() or root == Path("/") or ".." in root.parts:
        raise ConfigError("Unsafe state root")
    # Do not follow symlinks in existing path components.
    cursor = Path("/")
    for part in root.parts[1:]:
        cursor = cursor / part
        if cursor.is_symlink():
            raise ConfigError("Symlink in state root")
    if create:
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not root.is_dir():
        raise ConfigError("State root unavailable")
    if root.stat().st_uid != os.geteuid():
        raise ConfigError("State root must be owned by deployer user")
    if root.stat().st_mode & 0o077:
        raise ConfigError("State root must not be group/world accessible")
    return root

@contextmanager
def binding_lock(root, project_id, target_id, *, nonblocking=True):
    """All prepare/deploy operations must use this exact binding lock."""
    name = project_id + "--" + target_id + ".lock"
    path = root / name
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        mode = os.fstat(fd).st_mode
        if not stat.S_ISREG(mode) or os.fstat(fd).st_uid != os.geteuid():
            raise ConfigError("Unsafe lock file")
        with os.fdopen(fd, "r+") as lock:
            fd = -1
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | (fcntl.LOCK_NB if nonblocking else 0))
            yield
    finally:
        if fd >= 0:
            os.close(fd)
