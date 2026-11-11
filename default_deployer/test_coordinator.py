"""Disposable-target journal coordinator; not an operational deployer.

The coordinator intentionally has no CLI, Docker integration or remote API.
Do not use it for live application paths.
"""
from .core import SHA, ConfigError, identifier
from .operation_paths import record_operation_paths_locked
from .recovery import _append_operation_event_locked, _read_rows, _operations_path
from .safety import safe_state_root, binding_lock
from .transaction import install_test_snapshot, TransactionError


def run_disposable_operation(state_root, project_id, target_id, operation_id,
                             commit, source, destination, persistence, runner,
                             *, execute=False):
    if not execute:
        raise TransactionError("Explicit disposable-test authorization required")
    identifier(project_id, "project id")
    identifier(target_id, "target id")
    if not isinstance(commit, str) or not SHA.fullmatch(commit):
        raise ConfigError("Exact commit SHA required")
    root = safe_state_root(state_root)
    # Hold one lock from admission through terminal journal event/rollback.
    # Nested public append calls would re-acquire the same flock and fail.
    with binding_lock(root, project_id, target_id):
        record_path = _operations_path(root, project_id, target_id)
        _read_rows(record_path)  # Fail closed before beginning a new operation.
        _append_operation_event_locked(root, project_id, target_id, operation_id,
                                       commit, "started")

        def record(state):
            _append_operation_event_locked(root, project_id, target_id, operation_id,
                                           commit, state)

        def record_paths(destination_path, stage_path, backup_path):
            record_operation_paths_locked(root, project_id, target_id, operation_id,
                                          commit, destination_path, stage_path, backup_path)

        # A process crash releases the flock, but leaves a non-terminal journal
        # entry that prevents the next operation from starting.
        return install_test_snapshot(source, destination, persistence, runner,
                                     execute=True, on_event=record, on_paths=record_paths)
