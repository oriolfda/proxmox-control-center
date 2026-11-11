# Default Deployer — PCC canonical integration

The canonical development repository is **proxmox-control-center**, branch `qa`. The separate `pcc-orchestrator` repository is only a legacy/reference source.

The reusable `default_deployer/` package, tests and documentation have been transferred to PCC. The PCC Docker image includes the Python package, and the PCC backend exposes read-only `GET /api/deployer/capabilities`.

The current library includes configuration, exact-SHA planning, opt-in Git preparation, preflight, non-destructive Compose checks, an isolated transaction prototype, a restricted Docker adapter, journals and recovery assessment. **These are not integrated into an operational deployment engine.** There are no live deployment routes, UI wizard, remote agent or automatic recovery. The Docker adapter's health check intentionally fails closed.

Before enabling execution: integrate durable transaction recovery, enforce path safety, implement application health probes, secure authenticated orchestration, target installation and comprehensive tests. Do not execute prototypes on live CTs.
