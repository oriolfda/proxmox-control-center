"""Durable append-only transaction event journal.

This module is library-only and does not authorize deployment execution.
"""
import json
import os
from pathlib import Path
import stat
import time
from .core import ConfigError, identifier, SHA
from .safety import safe_state_root, binding_lock

STATES = frozenset({"started", "staged", "stopped", "installed", "healthy",
                    "rollback_started", "rolled_back", "failed", "needs_recovery"})
TERMINAL = frozenset({"healthy", "rolled_back", "failed"})
TRANSITIONS = {
    None: {"started"},
    "started": {"staged", "failed", "needs_recovery"},
    "staged": {"stopped", "failed", "needs_recovery"},
    "stopped": {"installed", "rollback_started", "needs_recovery"},
    "installed": {"healthy", "rollback_started", "needs_recovery"},
    "rollback_started": {"rolled_back", "needs_recovery"},
    "needs_recovery": {"rollback_started", "failed"},
    "healthy": set(), "rolled_back": set(), "failed": set(),
}

class JournalError(RuntimeError):
    pass

def _path(root, project_id, target_id):
    identifier(project_id, "project id")
    identifier(target_id, "target id")
    return root / (project_id + "--" + target_id + ".journal.jsonl")

def _read(path):
    if not path.exists():
        return []
    if path.is_symlink():
        raise JournalError("Symlink journal refused")
    if not stat.S_ISREG(path.stat().st_mode):
        raise JournalError("Journal must be a regular file")
    try:
        with path.open("r", encoding="utf-8") as stream:
            rows = [json.loads(line) for line in stream if line.strip()]
    except (OSError, ValueError) as exc:
        raise JournalError("Invalid journal; manual recovery required") from exc
    previous = None
    for row in rows:
        if not isinstance(row, dict) or row.get("state") not in TRANSITIONS.get(previous, set()):
            raise JournalError("Invalid journal transition; manual recovery required")
        previous = row["state"]
    return rows

def journal_status(state_root, project_id, target_id):
    root = safe_state_root(state_root)
    rows = _read(_path(root, project_id, target_id))
    state = rows[-1]["state"] if rows else None
    return {"state": state, "needs_recovery": state not in TERMINAL and state is not None,
            "events": len(rows)}

def append_event(state_root, project_id, target_id, commit, state):
    """Append a validated, fsynced event under the shared binding lock.

    Callers must not hold binding_lock already: this function acquires it.
    No automatic recovery or Docker actions are performed.
    """
    if not isinstance(commit, str) or not SHA.fullmatch(commit):
        raise ConfigError("Exact commit SHA required")
    if state not in STATES:
        raise ConfigError("Unknown transaction state")
    root = safe_state_root(state_root)
    path = _path(root, project_id, target_id)
    with binding_lock(root, project_id, target_id):
        rows = _read(path)
        previous = rows[-1]["state"] if rows else None
        if state not in TRANSITIONS[previous]:
            raise JournalError("Disallowed transaction state transition")
        if rows and any(row.get("commit") != commit for row in rows):
            raise JournalError("Commit changed within transaction")
        record = {"schema_version": 1, "state": state, "commit": commit,
                  "timestamp_ns": time.time_ns()}
        fd = os.open(path, os.O_CREAT | os.O_APPEND | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
                raise JournalError("Unsafe journal permissions")
            with os.fdopen(fd, "a", encoding="utf-8") as stream:
                fd = -1
                stream.write(json.dumps(record, sort_keys=True) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
        finally:
            if fd >= 0:
                os.close(fd)
        return record
