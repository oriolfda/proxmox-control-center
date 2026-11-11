"""Single-binding-lock, read-only recovery snapshot for disposable targets."""
import json
import os
from pathlib import Path
import stat

from .core import ConfigError
from .filesystem_inspection import InspectionError, inspect_recovery_filesystem
from .operation_paths import _manifest_path
from .recovery import FINAL, RecoveryError, _operations_path, _read_rows
from .safety import binding_lock, safe_state_root


def inspect_locked_recovery(state_root, project_id, target_id, persistence):
    """Read journal, manifest and filesystem under one binding lock.

    This serializes cooperating deployer operations, but external filesystem
    writers remain possible. Never authorize automatic recovery.
    """
    root = safe_state_root(state_root)
    with binding_lock(root, project_id, target_id):
        rows = _read_rows(_operations_path(root, project_id, target_id))
        latest = {}
        for row in rows:
            latest[row["operation_id"]] = row
        pending = [row for row in latest.values() if row["state"] not in FINAL]
        result = {"requires_manual_recovery": bool(pending),
                  "consistent_binding_snapshot": True,
                  "external_mutations_excluded": False,
                  "automatic_actions_allowed": False,
                  "manifest": None, "filesystem": None}
        if not pending:
            result["reason"] = "no_pending_operation"
            return result
        if len(pending) != 1:
            raise RecoveryError("Ambiguous pending operations")
        operation = pending[0]
        result["operation"] = operation.copy()
        path = _manifest_path(root, project_id, target_id, operation["operation_id"])
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except FileNotFoundError:
            result["reason"] = "missing_operation_manifest"
            return result
        except OSError as exc:
            raise RecoveryError("Cannot open operation manifest") from exc
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                    or info.st_mode & 0o077 or info.st_nlink != 1):
                raise RecoveryError("Unsafe operation manifest")
            with os.fdopen(fd, "r", encoding="utf-8") as stream:
                fd = -1
                manifest = json.load(stream)
        except (OSError, ValueError, UnicodeError) as exc:
            raise RecoveryError("Unreadable operation manifest") from exc
        finally:
            if fd >= 0:
                os.close(fd)
        if not isinstance(manifest, dict) or set(manifest) != {
                "operation_id", "commit", "destination", "stage", "backup"}:
            raise RecoveryError("Invalid operation manifest")
        if (manifest["operation_id"] != operation["operation_id"]
                or manifest["commit"] != operation["commit"]):
            raise RecoveryError("Operation manifest identity mismatch")
        paths = [manifest[key] for key in ("destination", "stage", "backup")]
        if any(not isinstance(p, str) or not Path(p).is_absolute()
               or Path(p) == Path("/") or ".." in Path(p).parts for p in paths):
            raise RecoveryError("Unsafe manifest paths")
        if len(set(paths)) != 3 or any(
                a in b.parents or b in a.parents
                for i, a in enumerate(map(Path, paths))
                for b in list(map(Path, paths))[i + 1:]):
            raise RecoveryError("Overlapping manifest paths")
        result["manifest"] = manifest
        try:
            result["filesystem"] = inspect_recovery_filesystem(*paths, persistence)
        except (InspectionError, ConfigError) as exc:
            result["reason"] = "unsafe_or_unreadable_filesystem"
            result["inspection_error"] = str(exc)
            return result
        filesystem = result["filesystem"]
        if not filesystem["destination"]["exists"]:
            result["reason"] = "destination_missing"
        elif not all(filesystem["persistence_present"].values()):
            result["reason"] = "persistence_missing"
        else:
            result["reason"] = "manual_runtime_and_content_verification_required"
        return result
