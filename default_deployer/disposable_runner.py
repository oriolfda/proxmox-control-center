"""Local executable runner for disposable integration fixtures only.

Runs a fixture-owned healthcheck script from a private temporary directory.
Not connected to Docker, SSH, CLI or PCC endpoints.
"""
import os
from pathlib import Path
import stat
import subprocess

from .transaction import TransactionError


class DisposableProcessRunner:
    def __init__(self, allowed_root, *, timeout=5):
        self.root = Path(allowed_root).resolve(strict=True)
        if not self.root.is_dir() or self.root.is_symlink():
            raise TransactionError("Invalid disposable root")
        if not isinstance(timeout, (int, float)) or not 0 < timeout <= 30:
            raise TransactionError("Invalid healthcheck timeout")
        self.timeout = timeout

    def _target(self, destination):
        path = Path(destination)
        if path.is_symlink() or path.resolve(strict=True).parent != self.root:
            raise TransactionError("Target must be a direct child of disposable root")
        return path

    def stop(self, destination):
        self._target(destination)
        return True  # No persistent process is managed by this fixture.

    def start(self, destination):
        self._target(destination)
        return True

    def health(self, destination):
        path = self._target(destination)
        script = path / "healthcheck.sh"
        if script.is_symlink() or not script.is_file():
            return False
        info = script.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            return False
        try:
            result = subprocess.run(
                ["/bin/sh", str(script)], cwd=path,
                env={"PATH": "/usr/bin:/bin"}, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=self.timeout, check=False)
            return result.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False
