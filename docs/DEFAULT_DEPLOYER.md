# PCC Default Deployer — initial development baseline

This portable component is independent of legacy O01, URIester, T01/P01 and any specific Git provider. It is designed to be installed once per target host, with explicit project/target bindings.

## Current implementation
- Strict JSON configuration schema v1, configurable environment and deployment/runtime roots.
- Read-only configuration checks, status and exact-commit planning.
- Eight isolated unit tests.
- Optional explicit `prepare --execute` operation: clones the configured Git branch, verifies its exact SHA, and atomically records a prepared source snapshot under an authorized state root.\n- No network listeners, bundled SSH keys, Docker execution, remote installation or application deployment.

**Application deployment execution is intentionally unavailable** until the authenticated transport, durable operations, per-project locking, safe staging and verified rollback are implemented. This code is not yet an operational deployer.

```sh
python -m default_deployer --config config/default-deployer.example.json check-config
python -m default_deployer --config config/default-deployer.example.json status
python -m default_deployer --config config/default-deployer.example.json plan example qa aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
python -m unittest discover -s tests -p 'test_default_deployer.py' -v
```

## Explicit source preparation (opt-in)

```sh
python -m default_deployer --config config/default-deployer.example.json prepare example qa aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa --state-root /srv/pcc/deployer-state --execute
```

This operation **does not deploy an application**. Use only against an authorized, disposable test target. Credentials are external; never put them in manifests or command arguments.

## Deployment preflight (read-only)

```sh
python -m default_deployer --config config/default-deployer.example.json deploy-preflight example qa aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa --state-root /srv/pcc/deployer-state
```

Verifies the prepared record, Git HEAD, Compose file and runtime environment without touching Docker or deployed application data. A ready result is **not** a deployment. TOCTOU-safe locking, immutable source snapshots and path/symlink hardening are still required before implementing live deployment.

## Compose configuration check (non-destructive)

```sh
python -m default_deployer --config config/default-deployer.example.json compose-check example qa aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa --state-root /srv/pcc/deployer-state
```

Checks the verified prepared source and runs only `docker compose config --quiet`, under the same per-binding lock used by `prepare`. This does **not** start, stop or build containers. Existing state roots must be private (mode 0700) and owned by the deployer user. The next milestone is a transactional deployment runner with crash recovery and verified rollback; do not grant this version unattended production deployment rights.

## Next milestones
1. Authenticated orchestrator/deployer transport, least-privilege target grants and durable audit.
2. Idempotent prepare/deploy by exact SHA, locking across the entire transaction.
3. Docker Compose execution, health checks, safe path handling, persistence protection and verified rollback, tested on disposable targets.
4. Installer/wizard and PCC project/environment integration with explicit administrator authorization.

Original deployment code is preserved unchanged in `legacy_deploy/`.
