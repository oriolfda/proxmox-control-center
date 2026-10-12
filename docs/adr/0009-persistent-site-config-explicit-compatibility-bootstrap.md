# ADR 0009: Persistent Site Configuration And Explicit Compatibility Bootstrap

Status: Accepted

## Context

Phase 1 introduced a Site Configuration model, but the process-level
`SITE_CONFIG` still defaulted to the URIester compatibility bootstrap. That
made a fresh product installation implicitly inherit URIester CT IDs, IPs,
storage paths and provider assumptions.

A portable Proxmox Control Center installation must start with no site topology
until an administrator configures or discovers it.

## Decision

The product default is an empty persistent Site Configuration.

Site topology is local runtime configuration under the persistent data
directory. If no persisted configuration exists, the backend creates a valid
empty configuration with zero hosts and no provider topology.

The URIester bootstrap remains available only through an explicit
compatibility mechanism. It is not the default and absence of a persisted
configuration never means "load URIester".

Site Configuration has a schema version. Unknown schema versions fail
explicitly and are not reinterpreted silently.

Site Configuration must not contain credential or secret values. It may contain
opaque credential references only.

If the persisted configuration is corrupt or invalid, the backend must expose
that state. It must not silently replace the file with an empty configuration.

## Consequences

- Fresh installs contain zero URIester hosts, VMIDs, IPs or storage paths.
- Existing compatibility tests and reference comparisons must opt in to the
  URIester bootstrap explicitly.
- Future onboarding can populate persistent Site Configuration without
  changing Core consumers.
- Future migrations can key off the schema version.

## Baseline Conflict

The URIester baseline assumes CT110-CT113 and related paths/IPs as the active
site topology. This remains available for compatibility mode but is no longer
normal product boot behavior.

## Open Follow-up

- Onboarding remains a later phase.
- Credential storage remains a later phase.
- Full provider degradation remains a later phase.
- Site Configuration editing and migration tooling remain future work.
