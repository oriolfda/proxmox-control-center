"""Durable, write-once path evidence for disposable operations.

Caller must hold the project/target binding lock when writing.
"""
import json
import os
from pathlib import Path
import stat

from .core import ConfigError, SHA, identifier
from .recovery import OPERATION_ID, RecoveryError, _read_rows, _operations_path
from .safety import binding_lock, safe_state_root


def _manifest_path(root, project_id, target_id, operation_id):
    identifier(project_id, "project id")
    identifier(target_id, "target id")
    if not isinstance(operation_id, str) or not OPERATION_ID.fullmatch(operation_id):
        raise ConfigError("Invalid operation id")
    return root / (project_id + "--" + target_id + "--" + operation_id + ".paths.json")


def record_operation_paths_locked(root, project_id, target_id, operation_id,
                                  commit, destination, stage, backup):
    """Write a manifest once, before any runtime stop or destination mutation."""
    if not isinstance(commit, str) or not SHA.fullmatch(commit):
        raise ConfigError("Invalid commit")
    rows = _read_rows(_operations_path(root, project_id, target_id))
    latest = next((row for row in reversed(rows) if row["operation_id"] == operation_id), None)
    if latest is None or latest["commit"] != commit or latest["state"] != "started":
        raise RecoveryError("Paths require a matching started operation")
    paths = [Path(p) for p in (destination, stage, backup)]
    if any(not p.is_absolute() or ".." in p.parts or p == Path("/") for p in paths):
        raise ConfigError("Unsafe operation paths")
    if len(set(paths)) != 3 or any(a in b.parents or b in a.parents for i, a in enumerate(paths) for b in paths[i + 1:]):
        raise ConfigError("Operation paths must be distinct and non-overlapping")
    payload = {"operation_id": operation_id, "commit": commit,
               "destination": str(paths[0]), "stage": str(paths[1]), "backup": str(paths[2])}
    path = _manifest_path(root, project_id, target_id, operation_id)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            fd = -1
            json.dump(payload, stream, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        directory_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if fd >= 0:
            os.close(fd)
    return payload


def inspect_operation_paths(state_root, project_id, target_id, operation_id):
    """Read-only validated manifest; never infer that any listed path is safe to mutate."""
    root = safe_state_root(state_root)
    path = _manifest_path(root, project_id, target_id, operation_id)
    with binding_lock(root, project_id, target_id):
        rows = _read_rows(_operations_path(root, project_id, target_id))
        matching = [row for row in rows if row["operation_id"] == operation_id]
        if not matching:
            raise RecoveryError("Unknown operation")
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except FileNotFoundError:
            return {"operation_id": operation_id, "manifest_present": False,
                    "automatic_actions_allowed": False}
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                    or info.st_mode & 0o077 or info.st_nlink != 1):
                raise RecoveryError("Unsafe paths manifest")
            with os.fdopen(fd, "r", encoding="utf-8") as stream:
                fd = -1
                data = json.load(stream)
        except (OSError, ValueError, UnicodeError) as exc:
            raise RecoveryError("Unreadable paths manifest") from exc
        finally:
            if fd >= 0:
                os.close(fd)
        if not isinstance(data, dict) or set(data) != {"operation_id", "commit", "destination", "stage", "backup"}:
            raise RecoveryError("Invalid paths manifest")
        if data["operation_id"] != operation_id or data["commit"] != matching[-1]["commit"]:
            raise RecoveryError("Manifest identity mismatch")
        paths = [data[k] for k in ("destination", "stage", "backup")]
        if any(not isinstance(p, str) or not Path(p).is_absolute() or ".." in Path(p).parts or Path(p) == Path("/") for p in paths):
            raise RecoveryError("Unsafe manifest path")
        if len(set(paths)) != 3:
            raise RecoveryError("Duplicate manifest paths")
        return {**data, "manifest_present": True, "automatic_actions_allowed": False}
