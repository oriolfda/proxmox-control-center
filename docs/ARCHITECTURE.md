# Proxmox Control Center Target Architecture

This document defines the approved target architecture for the generic
Proxmox Control Center product. It complements `URIester-BASELINE.md`, which
documents the current URIester-specific baseline.

## Approved Decisions

- The product is an incremental migration from the URIester Control Center
  baseline, not a rewrite.
- The architecture separates Core, Providers, Site Configuration and User
  Preferences.
- Core must preserve the baseline lifecycle unless an approved ADR explicitly
  changes it:
  `Discover -> Install -> Apps -> Start/Stop/Restart/Logs -> Update -> Uninstall`.
- Infrastructure identity must not be encoded in Core logic.
- Discovery does not imply trust or write permission.
- Capability and policy are independent concepts.
- Backend authorization is authoritative; frontend controls are only a
  reflection of backend decisions.
- Optional providers must degrade gracefully when not configured.
- Runtime state remains separate from source configuration.
- The immutable reference repository remains the behavioral comparison point.

Formal decision records live in `docs/adr/`.

## Current Baseline

The baseline is a FastAPI backend, a static browser UI and an isolated renderer.
Most orchestration currently lives in `app/main.py`, and many URIester
infrastructure assumptions are hard-coded:

- CT IDs `110-113`;
- IPs `192.168.0.200`, `192.168.0.210`, `192.168.0.215-218`;
- Proxmox node name `proxmox`;
- fixed storage roots;
- fixed network interface names;
- fixed SSH users and wrapper paths;
- URIester branding and app URL overrides.

`URIester-BASELINE.md` is the source of truth for current behavior to preserve.

## Target Boundaries

### Core

Core owns product workflows and common user experience:

- UI shell and navigation;
- Apps, Containers, Discover and Network views;
- lifecycle orchestration;
- installer orchestration;
- update orchestration;
- uninstall orchestration;
- long-running sessions, progress and consoles;
- cancellation semantics;
- rollback coordination;
- placement planning;
- common inventory models;
- authorization checks using site policy;
- i18n integration points.

Core must not hard-code site identity such as CT IDs, node names, IP addresses,
storage roots, interface names, SSH usernames or URIester display names.

### Providers

Providers own integration with external systems:

- Proxmox provider: virtualization inventory, node resources, VM/LXC lifecycle,
  storage, snapshots/backups and host capability discovery.
- Docker provider: app runtime inventory, Compose project discovery, image and
  container metadata, ports, networks, health and app lifecycle actions.
- TrueNAS provider: optional storage/catalog functionality where configured.
- Nginx Proxy Manager provider: proxy inventory and health checks, initially
  preserving current read-only capabilities.
- Future providers: added behind the same conceptual boundary.

Provider details are implementation work. This document defines
responsibilities, not final Python classes, database schemas or API routes.

### Site Configuration

Site configuration records what this installation is allowed to manage:

- provider endpoints;
- credential references;
- discovered and configured hosts;
- host access policies;
- capabilities;
- storage roots;
- placement policies;
- administrative constraints.

Configuration must reference credentials, not embed secret values.

### User Preferences

User preferences contain presentation choices, not infrastructure authority:

- language;
- display names;
- icon overrides;
- preferred grouping/sorting/filtering;
- other UI presentation preferences.

User preferences may change how the system is displayed. They must not grant
write permission.

## Conceptual Interfaces

The product should converge on conceptual interfaces like these without
committing to final implementation details yet:

- Inventory providers expose discovered resources and their observed
  capabilities.
- Runtime providers expose app/container status and lifecycle operations.
- Protection providers expose backup/snapshot/protection capabilities for
  update safety.
- Placement planning consumes app requirements, host capabilities and backend
  policy, then returns eligible candidates and an explanation. For installing
  a new app, eligible candidates are only hosts whose policy is `managed`.
- Authorization checks consume requested operation, subject resource and site
  policy, then allow or deny before any mutation.

Exact module layout, persistence format and API shape remain future work.

## Data Categories

### Source Configuration

Source configuration is versioned product or default configuration. It must not
contain deployment-specific secrets or runtime state.

### Site Configuration

Site configuration is installation-specific and should be portable between
runtime restarts. It can contain non-secret infrastructure references and
credential references.

### Runtime State

Runtime state includes inventory snapshots, task journals, sessions, logs,
rollback state, generated Compose files, generated credentials and provider
observations. It must not become source configuration.

### User Preferences

Preferences personalize the UI and may be reset without changing provider
authority.

## Migration Principles

- Extract abstractions and configuration first.
- Remove hard-codes only after the replacement behavior is covered.
- Preserve the baseline behavior at every phase.
- Keep each phase coherent and testable.
- Compare behavior against `../reference-control-center` when behavior matters.
- Do not use production infrastructure as an autonomous laboratory.

## Future Work

- Define persistent site configuration storage.
- Move hard-coded hosts, paths, node names and interfaces out of Core.
- Introduce provider modules behind stable internal boundaries.
- Add backend policy enforcement and tests for managed, limited and readonly.
- Convert URIester-specific UI text to product-neutral i18n keys.
- Decide which current TrueNAS catalog behavior belongs to Core versus a
  catalog/provider boundary.

## Open Questions

- Exact persistence format for site configuration.
- Exact provider interface signatures.
- How much of the existing TrueNAS Apps renderer remains provider-specific
  versus catalog-specific.
- Whether proxy providers beyond NPM need write capabilities.
- How app URL resolution should combine proxy data, discovered ports and user
  overrides.
