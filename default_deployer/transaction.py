"""Explicit deployment transaction, intentionally restricted to disposable test targets.

This module is not wired to the CLI or remote API. A caller must supply a
runner and explicitly opt in. No default Docker runner is provided.
"""
from dataclasses import dataclass
from pathlib import Path
import os
import shutil
import tempfile

from .core import ConfigError

class TransactionError(RuntimeError):
    pass

@dataclass(frozen=True)
class TransactionResult:
    state: str
    previous_restored: bool

def _assert_regular_dir(path, *, may_be_absent=False):
    path = Path(path)
    if path.is_symlink():
        raise TransactionError("Symlink directory refused")
    if path.exists() and not path.is_dir():
        raise TransactionError("Not a directory")
    if not path.exists() and not may_be_absent:
        raise TransactionError("Directory missing")
    return path

def install_test_snapshot(source, destination, persistence, runner, *, execute=False, on_event=None, on_paths=None):
    """Swap application files with rollback on failed startup.

    This is an isolated prototype. The source must already be authenticated
    and SHA-verified by its caller. The destination must be disposable.
    The runner interface is stop(path), start(path), health(path) -> bool.
    The function never deletes or moves persistent entries.
    """
    if on_paths is not None and not callable(on_paths):
        raise ConfigError("on_paths must be callable")
    if on_event is not None and not callable(on_event):
        raise ConfigError("on_event must be callable")
    if not execute:
        raise TransactionError("Explicit execution authorization required")
    source = _assert_regular_dir(source)
    destination = _assert_regular_dir(destination, may_be_absent=True)
    if source.resolve() == destination.resolve() or source in destination.parents or destination in source.parents:
        raise TransactionError("Source and destination must be separate")
    if not isinstance(persistence, (tuple, list)) or any(
        not isinstance(x, str) or not x or x in (".", "..")
        or "/" in x or "\\" in x for x in persistence
    ) or len(persistence) != len(set(persistence)):
        raise ConfigError("Invalid persistence entries")
    if not all(callable(getattr(runner, method, None)) for method in ("stop", "start", "health")):
        raise ConfigError("Runner must implement stop, start and health")
    parent = destination.parent
    _assert_regular_dir(parent)
    if not destination.exists():
        raise TransactionError("Destination must already exist for safe rollback")
    # Reject symlinks in the top-level entries to avoid traversing unexpected paths.
    for directory in (source, destination):
        for item in directory.iterdir():
            if item.is_symlink():
                raise TransactionError("Symlink entries are not supported")
    if not all((destination / item).is_dir() and not (destination / item).is_symlink()
               for item in persistence):
        raise TransactionError("All persistence directories must already exist")
    if any((source / item).exists() for item in persistence):
        raise TransactionError("Source must not contain persistent entries")
    stage = Path(tempfile.mkdtemp(prefix=".pcc-stage-", dir=parent))
    backup = Path(tempfile.mkdtemp(prefix=".pcc-backup-", dir=parent))
    stopped = False
    committed = False
    if on_paths is not None:
        on_paths(destination, stage, backup)
    if on_event is not None:
        on_event('staged')
    try:
        for item in source.iterdir():
            if item.is_dir():
                shutil.copytree(item, stage / item.name, symlinks=True)
            else:
                shutil.copy2(item, stage / item.name, follow_symlinks=False)
        # Refuse symlinks anywhere in staged tree; protects file operations.
        if any(p.is_symlink() for p in stage.rglob("*")):
            raise TransactionError("Source contains nested symlinks")
        runner.stop(destination)
        stopped = True
        if on_event is not None:
            on_event('stopped')
        try:
            for item in list(destination.iterdir()):
                if item.name not in persistence:
                    item.rename(backup / item.name)
            for item in list(stage.iterdir()):
                item.rename(destination / item.name)
            if on_event is not None:
                on_event('installed')
            if not runner.start(destination) or not runner.health(destination):
                raise TransactionError("New version failed health validation")
            committed = True
            if on_event is not None:
                on_event('healthy')
        except Exception as original:
            if on_event is not None:
                on_event('rollback_started')
            try:
                runner.stop(destination)
                for item in list(destination.iterdir()):
                    if item.name not in persistence:
                        if item.is_dir():
                            shutil.rmtree(item)
                        else:
                            item.unlink()
                for item in list(backup.iterdir()):
                    item.rename(destination / item.name)
                if any(destination.iterdir()) and (not runner.start(destination) or not runner.health(destination)):
                    raise TransactionError("Rollback health verification failed")
            except Exception as rollback:
                # Keep the backup directory for manual recovery.
                raise TransactionError("CRITICAL: rollback failed; backup retained at " + str(backup)) from rollback
            if on_event is not None:
                on_event('rolled_back')
            raise TransactionError("Deployment failed; previous version restored") from original
        return TransactionResult("deployed", False)
    finally:
        if stage.exists():
            shutil.rmtree(stage)
        if committed or not stopped:
            if backup.exists():
                shutil.rmtree(backup)
