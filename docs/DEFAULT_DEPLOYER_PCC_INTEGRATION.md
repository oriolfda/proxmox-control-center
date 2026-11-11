# Default Deployer — PCC canonical integration

The canonical development repository is **proxmox-control-center**, branch `qa`.
The separate `pcc-orchestrator` repository is only a legacy/reference source.

The reusable `default_deployer/` package, tests and documentation are now in PCC.
The PCC image includes the Python package.

## Read-only PCC integration

- `GET /api/deployer/capabilities`: explicit feature flags; live execution disabled.
- `GET /api/deployer/inventory`: optional configured project/target bindings,
  operation counts and recovery-required flags. No repositories, local paths,
  credentials or operation identifiers are exposed.
- Configuration is **disabled by default**. To enable read-only inventory,
  provision `PCC_DEPLOYER_CONFIG_FILE` and `PCC_DEPLOYER_STATE_ROOT` as
  absolute paths in the PCC container. No paths are accepted from API callers.
- Invalid configuration or journal data fails closed with a generic 503.
- The inventory endpoint does not write deployment state or run Docker.

The library contains configuration, exact-SHA planning, opt-in Git preparation,
Compose checks, transaction prototypes and recovery assessment. These are **not**
integrated into an operational deployment engine. There are no live deployment
routes, UI wizard, remote agent or automatic recovery. Docker health checks
intentionally fail closed.

Before enabling execution: integrate durable transaction recovery, enforce path
safety, implement application health probes, secure authenticated orchestration,
target installation and comprehensive tests. Do not execute prototypes on live CTs.
