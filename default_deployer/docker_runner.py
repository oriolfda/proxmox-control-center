"""Restricted Docker Compose runner adapter (not connected to execution CLI).

This adapter is only usable by an explicitly supplied transaction caller.
It never builds images, pulls images, or deletes volumes.
"""
import subprocess
from pathlib import Path
from .core import identifier, filename
from .transaction import TransactionError

class DockerComposeRunner:
    def __init__(self, project_id, compose_file="compose.yml", *, timeout=120):
        self.project_id = identifier(project_id, "project id")
        self.compose_file = filename(compose_file, "compose file")
        if not isinstance(timeout, int) or not 1 <= timeout <= 600:
            raise ValueError("Invalid timeout")
        self.timeout = timeout

    def _command(self, directory, *operation):
        directory = Path(directory)
        if not directory.is_absolute() or directory.is_symlink() or not directory.is_dir():
            raise TransactionError("Unsafe Compose directory")
        compose = directory / self.compose_file
        if compose.is_symlink() or not compose.is_file():
            raise TransactionError("Compose file unavailable")
        try:
            result = subprocess.run(
                ["docker", "compose", "-p", self.project_id, "-f", str(compose), *operation],
                cwd=directory, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=self.timeout, check=False)
        except (OSError, subprocess.SubprocessError) as exc:
            raise TransactionError("Docker Compose operation unavailable") from exc
        return result.returncode == 0

    def stop(self, directory):
        # No down: retain networks, volumes and existing resources.
        if not self._command(directory, "stop"):
            raise TransactionError("Docker Compose stop failed")

    def start(self, directory):
        # No build, pull or volume removal.
        return self._command(directory, "up", "-d", "--no-build", "--no-recreate")

    def health(self, directory):
        # Compose ps status alone does not prove application-level readiness.
        return False
