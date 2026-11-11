"""Read-only assessment of interrupted deployer transactions.

No automatic cleanup or Docker actions. Uses independent operation IDs and
fail-closed inspection to support future operator-guided recovery.
"""
import json
import os
from pathlib import Path
import re
import stat
from .core import ConfigError, SHA, identifier
from .safety import safe_state_root, binding_lock

OPERATION_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{7,79}\Z")
FINAL = frozenset({"healthy", "rolled_back", "failed"})
ALLOWED = {
    None: {"started"},
    "started": {"staged", "failed", "needs_recovery"},
    "staged": {"stopped", "failed", "needs_recovery"},
    "stopped": {"installed", "rollback_started", "needs_recovery"},
    "installed": {"healthy", "rollback_started", "needs_recovery"},
    "rollback_started": {"rolled_back", "needs_recovery"},
    "needs_recovery": {"rollback_started", "failed"},
    "healthy": set(), "rolled_back": set(), "failed": set(),
}

class RecoveryError(RuntimeError):
    pass

def _operations_path(root, project_id, target_id):
    identifier(project_id, "project id")
    identifier(target_id, "target id")
    return root / (project_id + "--" + target_id + ".operations.jsonl")

def _read_rows(path):
    """Read an owned private regular log without following symlinks.

    A truncated final record is treated as an interrupted write, never silently
    ignored or repaired. An operator must inspect it before any new operation.
    """
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return []
    except OSError as exc:
        raise RecoveryError("Cannot safely open operation log") from exc
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_mode & 0o077 or info.st_nlink != 1):
            raise RecoveryError("Unsafe operation log")
        with os.fdopen(fd, "rb") as stream:
            fd = -1
            data = stream.read()
    except OSError as exc:
        raise RecoveryError("Unreadable operation log; manual inspection required") from exc
    finally:
        if fd >= 0:
            os.close(fd)
    if data and not data.endswith(b"\n"):
        raise RecoveryError("Truncated operation log; manual inspection required")
    try:
        lines = data.decode("utf-8").splitlines()
        if any(not line.strip() for line in lines):
            raise RecoveryError("Blank operation record")
        rows = [json.loads(line) for line in lines]
    except (UnicodeError, ValueError) as exc:
        raise RecoveryError("Unreadable operation log; manual inspection required") from exc
    current = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"operation_id", "commit", "state"}:
            raise RecoveryError("Invalid operation record")
        op, sha, state = row["operation_id"], row["commit"], row["state"]
        if not isinstance(op, str) or not OPERATION_ID.fullmatch(op) or not isinstance(sha, str) or not SHA.fullmatch(sha):
            raise RecoveryError("Invalid operation identity or SHA")
        if state not in ALLOWED.get(current.get(op, (None, None))[0], set()):
            raise RecoveryError("Invalid state transition")
        if op in current and current[op][1] != sha:
            raise RecoveryError("Commit changed during operation")
        if op not in current and any(old_state not in FINAL for old_state, _ in current.values()):
            raise RecoveryError("Concurrent unfinished operations detected")
        current[op] = (state, sha)
    return rows

def assess_recovery(state_root, project_id, target_id):
    """Return status; never mutate state or attempt rollback."""
    root = safe_state_root(state_root)
    with binding_lock(root, project_id, target_id):
        rows = _read_rows(_operations_path(root, project_id, target_id))
    operations = {}
    for row in rows:
        operations[row["operation_id"]] = row
    pending = [row for row in operations.values() if row["state"] not in FINAL]
    return {"project_id": project_id, "target_id": target_id,
            "operations": len(operations), "requires_manual_recovery": bool(pending),
            "pending_operation_ids": sorted(row["operation_id"] for row in pending),
            "last_state": rows[-1]["state"] if rows else None}

def inspect_recovery_plan(state_root, project_id, target_id):
    """Describe next manual inspection step; never perform recovery actions.

    A journal is evidence of intent, NOT proof of filesystem or Docker state.
    All non-terminal states block new deployments until an operator verifies
    the target and explicitly resolves the incident.
    """
    root = safe_state_root(state_root)
    with binding_lock(root, project_id, target_id):
        rows = _read_rows(_operations_path(root, project_id, target_id))
    latest = {}
    for row in rows:
        latest[row["operation_id"]] = row
    pending = [row for row in latest.values() if row["state"] not in FINAL]
    if not pending:
        return {"requires_manual_recovery": False, "action": "none",
                "operation_id": None, "commit": None, "last_state": rows[-1]["state"] if rows else None,
                "automatic_actions_allowed": False}
    if len(pending) != 1:
        raise RecoveryError("Ambiguous pending operations")
    row = pending[0]
    state = row["state"]
    if state in ("started", "staged"):
        action = "inspect_staging_and_destination"
    elif state in ("stopped", "installed"):
        action = "inspect_destination_backup_and_runtime"
    else:
        action = "inspect_rollback_and_runtime"
    return {"requires_manual_recovery": True, "action": action,
            "operation_id": row["operation_id"], "commit": row["commit"],
            "last_state": state, "automatic_actions_allowed": False}


def append_operation_event(state_root, project_id, target_id, operation_id, commit, state):
    """Durably append a validated event; one active operation per binding.

    This API does not perform deployment, rollback or automatic recovery.
    """
    root = safe_state_root(state_root)
    with binding_lock(root, project_id, target_id):
        return _append_operation_event_locked(root, project_id, target_id, operation_id, commit, state)


def _append_operation_event_locked(root, project_id, target_id, operation_id, commit, state):
    """Internal helper: caller MUST hold the binding lock for the whole call."""
    if not isinstance(operation_id, str) or not OPERATION_ID.fullmatch(operation_id):
        raise ConfigError("Invalid operation id")
    if not isinstance(commit, str) or not SHA.fullmatch(commit):
        raise ConfigError("Invalid commit SHA")
    if state not in ALLOWED.get(None, set()) | set(ALLOWED):
        raise ConfigError("Invalid state")
    path = _operations_path(root, project_id, target_id)
    rows = _read_rows(path)
    last = next((row for row in reversed(rows) if row["operation_id"] == operation_id), None)
    previous = last["state"] if last else None
    if state not in ALLOWED[previous]:
        raise RecoveryError("Disallowed state transition")
    if last and last["commit"] != commit:
        raise RecoveryError("Commit mismatch")
    if last is None:
        other = {row["operation_id"]: row["state"] for row in rows}
        if any(v not in FINAL for v in other.values()):
            raise RecoveryError("Another operation requires recovery")
    event = {"operation_id": operation_id, "commit": commit, "state": state}
    # Refuse pre-existing hard links and unsafe files *before* writing.
    # O_EXCL prevents an attacker from replacing a missing log between
    # inspection and creation; a concurrent creator must retry safely.
    created = False
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_APPEND | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        created = True
    except FileExistsError:
        fd = os.open(path, os.O_APPEND | os.O_WRONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_mode & 0o077 or info.st_nlink != 1):
            raise RecoveryError("Unsafe operation log permissions")
        with os.fdopen(fd, "a", encoding="utf-8") as output:
            fd = -1
            output.write(json.dumps(event, sort_keys=True) + "\n")
            output.flush()
            os.fsync(output.fileno())
        if created:
            # Persist the directory entry as well as the file contents.
            directory_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
    finally:
        if fd >= 0:
            os.close(fd)
    return event
