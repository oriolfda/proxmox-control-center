"""Read-only, fail-closed filesystem evidence for manual deployer recovery.

Does not infer a successful deployment, follow symlinks, or alter any path.
"""
import os
from pathlib import Path
import stat

from .core import ConfigError


class InspectionError(RuntimeError):
    pass


def _inspect_directory(value):
    path = Path(value)
    if not path.is_absolute() or ".." in path.parts or path == Path("/"):
        raise ConfigError("Inspection path must be an absolute non-root path")
    cursor = Path("/")
    for part in path.parts[1:]:
        cursor = cursor / part
        try:
            info = cursor.lstat()
        except FileNotFoundError:
            return {"exists": False, "kind": "missing", "entries": None}
        except OSError as exc:
            raise InspectionError("Cannot inspect path safely") from exc
        if stat.S_ISLNK(info.st_mode):
            raise InspectionError("Symlink in inspection path")
        if cursor != path and not stat.S_ISDIR(info.st_mode):
            raise InspectionError("Non-directory ancestor")
    if not stat.S_ISDIR(info.st_mode):
        raise InspectionError("Expected directory")
    try:
        with os.scandir(path) as entries:
            names = []
            for entry in entries:
                if entry.is_symlink():
                    raise InspectionError("Symlink entry in inspected directory")
                names.append(entry.name)
    except OSError as exc:
        raise InspectionError("Cannot list directory") from exc
    return {"exists": True, "kind": "directory", "entries": sorted(names)}


def inspect_recovery_filesystem(destination, stage, backup, persistence):
    """Inspect explicit disposable paths without modifying them.

    This evidence must be paired with the operation journal by an operator;
    it never authorizes rollback or declares the runtime healthy.
    """
    paths = [Path(p) for p in (destination, stage, backup)]
    if len({str(p) for p in paths}) != 3:
        raise ConfigError("Inspection paths must be distinct")
    if any(a in b.parents or b in a.parents for i, a in enumerate(paths) for b in paths[i + 1:]):
        raise ConfigError("Inspection paths must not overlap")
    if not isinstance(persistence, (list, tuple)) or not persistence or any(
        not isinstance(name, str) or name in ("", ".", "..")
        or "/" in name or "\\" in name for name in persistence
    ) or len(set(persistence)) != len(persistence):
        raise ConfigError("Invalid persistence entries")
    result = {key: _inspect_directory(path) for key, path in
              zip(("destination", "stage", "backup"), paths)}
    destination_entries = result["destination"]["entries"]
    result["persistence_present"] = (
        {name: name in destination_entries for name in persistence}
        if destination_entries is not None else {name: False for name in persistence}
    )
    result["runtime_verified"] = False
    result["automatic_actions_allowed"] = False
    return result
