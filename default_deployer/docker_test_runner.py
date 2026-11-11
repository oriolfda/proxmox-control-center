"""Opt-in Docker Compose runner for disposable test targets only."""
import json
from pathlib import Path
import re
import subprocess
import time
from .transaction import TransactionError

PROJECT = re.compile(r"pcc-test-[a-z0-9][a-z0-9-]{2,40}\Z")

class DockerTestRunner:
    def __init__(self, sandbox_root, project_name, *, execute=False, timeout=60, command_runner=None):
        if not execute or not isinstance(project_name, str) or not PROJECT.fullmatch(project_name):
            raise TransactionError("Explicit opt-in and pcc-test-* project required")
        root = Path(sandbox_root)
        if not root.is_absolute() or root.is_symlink() or not root.is_dir():
            raise TransactionError("Existing absolute sandbox root required")
        self.root = root.resolve(strict=True)
        if not isinstance(timeout, (int, float)) or not 0 < timeout <= 180:
            raise TransactionError("Invalid timeout")
        self.project_name = project_name
        self.timeout = timeout
        self.command_runner = command_runner or subprocess.run

    def _target(self, destination):
        path = Path(destination)
        if path.is_symlink() or not path.is_dir() or path.resolve(strict=True).parent != self.root:
            raise TransactionError("Target must be direct sandbox child")
        if (path / "compose.yaml").is_symlink() or not (path / "compose.yaml").is_file():
            raise TransactionError("compose.yaml required")
        return path

    def _run(self, destination, *args):
        path = self._target(destination)
        command = ["docker", "compose", "--project-name", self.project_name,
                   "--project-directory", str(path), "-f", str(path / "compose.yaml"), *args]
        try:
            return self.command_runner(command, cwd=str(path), timeout=self.timeout,
                                       capture_output=True, text=True, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise TransactionError("Docker Compose command failed") from exc

    def stop(self, destination):
        if self._run(destination, "stop").returncode:
            raise TransactionError("Docker Compose stop failed")
        return True

    def start(self, destination):
        if self._run(destination, "up", "-d", "--remove-orphans").returncode:
            raise TransactionError("Docker Compose up failed")
        return True

    def health(self, destination):
        deadline = time.monotonic() + self.timeout
        while True:
            if self._health_once(destination):
                return True
            if time.monotonic() >= deadline:
                return False
            time.sleep(min(1, max(0, deadline - time.monotonic())))

    def _health_once(self, destination):
        result = self._run(destination, "ps", "--all", "--format", "json")
        if result.returncode:
            return False
        try:
            raw = result.stdout.strip()
            containers = json.loads(raw) if raw.startswith("[") else [json.loads(line) for line in raw.splitlines()]
            return bool(containers) and all(
                isinstance(item, dict) and item.get("State", "").lower() == "running"
                and item.get("Health", "").lower() in ("healthy", "")
                for item in containers)
        except (ValueError, AttributeError, TypeError):
            return False
