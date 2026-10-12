# ADR 0008: Application Boot Is Independent From Provider Configuration

Status: Accepted

## Context

A new Proxmox Control Center installation must be able to start before any
provider credentials, host access, Docker socket, SSH keys or optional provider
resources have been configured.

The URIester baseline requires Proxmox API environment variables at import time
and the Compose file mounts URIester-specific SSH, Docker and NPM resources.
That prevents `git clone -> install/setup -> browser` for a new installation.

## Decision

Application boot is independent from provider configuration.

The backend and renderer must be able to start without Proxmox, Docker hosts,
TrueNAS or Nginx Proxy Manager configured. Missing providers are represented as
`not_configured` or unavailable provider state, not as process failure.

Application health is distinct from provider availability:

- application health means the process can start, serve the UI and answer core
  health/status APIs;
- provider availability means a configured provider is reachable and usable.

`/api/health` may report the application as healthy while also reporting
Proxmox or another provider as `not_configured`.

## Consequences

- Provider clients must not be constructed as mandatory import-time side
  effects.
- Compose defaults must not require site-specific mounts or credentials merely
  to start the product.
- Optional providers should degrade explicitly instead of blocking the whole
  app.
- Onboarding and credential storage can be added after boot is reliable.

## Baseline Conflict

The URIester baseline assumes Proxmox API token variables, SSH key mounts,
known hosts, Docker socket access and NPM SQLite access exist in the runtime
environment.

This ADR makes those resources optional for boot. It does not remove URIester
compatibility behavior or the URIester bootstrap site configuration.

## Open Follow-up

- Persistent Site Configuration remains a later phase.
- Secure provider credential storage remains a later phase.
- Onboarding remains a later phase.
- Full provider degradation audit remains a later phase.
