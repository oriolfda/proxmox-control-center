# Default Deployer — isolated transaction prototype

`default_deployer.transaction.install_test_snapshot` is a **library-only** prototype for disposable test directories. It is deliberately not connected to the CLI, PCC, SSH, API or production Docker.

Its caller must authenticate the operation, verify the exact SHA, acquire the shared binding lock, provide a runner implementing `stop/start/health`, and explicitly set `execute=True`. There is no built-in Docker runner.

The prototype stages new files, leaves explicitly declared persistent directories untouched, and attempts to restore the previous application files if startup or health validation fails. The tests exercise success, rollback, persistent data and symlink rejection.

**Not production ready.** Remaining gaps include crash-safe journaling, cross-filesystem checks, root/ancestor symlink defenses, ownership checks, race-free path handling, process restart recovery, rollback on interruption, Compose volume and database migration semantics, immutable source verification, and explicit authenticated authorization. Do not call this library on a live CT.
