# Read-only recovery inspection plan

`inspect_recovery_plan(state_root, project_id, target_id)` examines the
validated operation journal under the binding lock and returns a conservative
manual inspection category. It never performs a filesystem change, rollback,
Docker action or journal transition.

- `started` / `staged`: inspect staging and destination.
- `stopped` / `installed`: inspect destination, backup and runtime.
- `rollback_started` / `needs_recovery`: inspect rollback and runtime.
- Terminal operations: no pending recovery indicated by journal.

**Journal state is not filesystem truth.** Every non-terminal state requires
operator verification. No automatic recovery or deployment is enabled.
