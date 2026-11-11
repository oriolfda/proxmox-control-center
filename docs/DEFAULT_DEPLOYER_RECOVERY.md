# Default Deployer — operation IDs and recovery assessment

`default_deployer.recovery` introduces a separate append-only JSONL journal for
multiple sequential operations on one project/target binding.

- Every operation has a caller-supplied unique ID and immutable exact commit SHA.
- One unfinished operation blocks the start of another on that binding.
- All writes use the shared per-binding lock and `fsync`.
- Read-only `assess_recovery` detects incomplete operations and malformed logs.
- Recovery remains **manual**: there is no Docker action, auto-rollback or
  cleanup initiated by this module.

**Important:** This is an experimental companion to `journal.py`, not a
migration of its existing on-disk format. The transaction prototype and Docker
runner are **not yet integrated** with this journal. A journal is evidence of
recorded state, not proof of application health or crash-safe rollback. Before
production use, implement atomic durable recovery metadata, startup reconciliation,
strict path confinement, health probes, and authenticated execution authorization.
