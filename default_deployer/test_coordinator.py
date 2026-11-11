"""Disposable-target journal coordinator; not an operational deployer.

The coordinator intentionally has no CLI, Docker integration or remote API.
Do not use it for live application paths.
"""
from .core import SHA, ConfigError, identifier
from .recovery import append_operation_event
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
    append_operation_event(state_root, project_id, target_id, operation_id,
                           commit, "started")

    def record(state):
        append_operation_event(state_root, project_id, target_id, operation_id,
                               commit, state)

    try:
        result = install_test_snapshot(source, destination, persistence, runner,
                                       execute=True, on_event=record)
    except Exception:
        # A failed rollback or interrupted operation MUST remain unfinished.
        # No automatic transition to 'failed' is safe without knowing the state.
        raise
    return result
