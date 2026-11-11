"""Durable QA approval tied to a completed deployment journal operation."""
import json
import os
from pathlib import Path
import stat

from default_deployer.core import ConfigError, SHA, identifier
from default_deployer.recovery import OPERATION_ID, RecoveryError, _read_rows, _operations_path
from default_deployer.safety import safe_state_root, binding_lock


def _approval_path(root, project_id, target_id, operation_id):
    identifier(project_id, "project id")
    identifier(target_id, "target id")
    if not isinstance(operation_id, str) or not OPERATION_ID.fullmatch(operation_id):
        raise ConfigError("Invalid operation id")
    return root / (project_id + "--" + target_id + "--" + operation_id + ".qa-approved.json")


def _latest_healthy(rows, operation_id, commit):
    matching = [row for row in rows if row["operation_id"] == operation_id]
    if not matching or matching[-1]["state"] != "healthy" or matching[-1]["commit"] != commit:
        raise RecoveryError("QA approval requires a matching healthy operation")
    if rows[-1]["operation_id"] != operation_id:
        raise RecoveryError("QA approval requires latest deployment operation")


def approve_qa(state_root, project_id, target_id, operation_id, commit, *, approved=False):
    if not approved:
        raise ConfigError("Explicit manual QA approval required")
    if not isinstance(commit, str) or not SHA.fullmatch(commit):
        raise ConfigError("Invalid commit SHA")
    root = safe_state_root(state_root)
    path = _approval_path(root, project_id, target_id, operation_id)
    with binding_lock(root, project_id, target_id):
        _latest_healthy(_read_rows(_operations_path(root, project_id, target_id)), operation_id, commit)
        payload = {"schema_version": 1, "project_id": project_id, "target_id": target_id,
                   "operation_id": operation_id, "commit": commit, "approved": True}
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except FileExistsError as exc:
            raise RecoveryError("QA approval already recorded") from exc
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


def read_qa_approval(state_root, project_id, target_id, operation_id, commit):
    root = safe_state_root(state_root)
    path = _approval_path(root, project_id, target_id, operation_id)
    with binding_lock(root, project_id, target_id):
        rows = _read_rows(_operations_path(root, project_id, target_id))
        _latest_healthy(rows, operation_id, commit)
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except FileNotFoundError:
            return None
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                    or info.st_mode & 0o077 or info.st_nlink != 1):
                raise RecoveryError("Unsafe QA approval record")
            with os.fdopen(fd, "r", encoding="utf-8") as stream:
                fd = -1
                payload = json.load(stream)
        except (ValueError, UnicodeError, OSError) as exc:
            raise RecoveryError("Unreadable QA approval record") from exc
        finally:
            if fd >= 0:
                os.close(fd)
        expected = {"schema_version": 1, "project_id": project_id, "target_id": target_id,
                    "operation_id": operation_id, "commit": commit, "approved": True}
        if payload != expected:
            raise RecoveryError("QA approval identity mismatch")
        return payload
