# ADR 0001: Separate Core, Providers, Site Configuration And User Preferences

Status: Accepted

## Context

The URIester baseline mixes product workflows with URIester infrastructure
identity. Current Core-like code knows fixed CT IDs, IP addresses, node names,
storage roots, wrapper paths and display names.

The generic product must run in different Proxmox environments without
embedding URIester assumptions.

## Decision

The product architecture separates:

- Core: UI, lifecycle, Discover, installer, updates, consoles, Apps,
  Containers, Network and common orchestration.
- Providers: Proxmox, Docker, TrueNAS, Nginx Proxy Manager and future
  integrations.
- Site configuration: discovered/configured hosts, endpoints, credential
  references, storage, capabilities and policies.
- User preferences: language, display names, icons and presentation choices.

Core must consume provider observations and site configuration. Core must not
hard-code infrastructure identity.

## Consequences

- URIester constants must be moved behind site configuration or provider
  configuration during migration.
- Provider absence must produce degraded behavior where possible, not global
  product failure.
- User preferences cannot grant authority.
- Refactors should extract boundaries before deleting hard-codes.

## Baseline Conflict

The baseline currently hard-codes host identity and placement in Core-adjacent
code. This ADR makes those hard-codes migration targets, not product behavior.

## Open Follow-up

The exact persistence format for site configuration is future work.
