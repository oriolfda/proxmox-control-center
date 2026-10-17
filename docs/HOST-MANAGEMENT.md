# Host Management

This document describes target host management semantics for the generic
product. It focuses on host identity, capability, policy and authorization.

## Approved Decisions

- Discovery does not imply trust.
- Capability describes what a host can technically do.
- Policy describes what Control Center is authorized to do.
- Capability and policy are independent and both are evaluated by the backend.
- Hosts support at least three policies: `managed`, `limited` and `readonly`.
- Only `managed` hosts can be candidates for installing a new app.
- `limited` and `readonly` hosts are never install placement candidates,
  including through Advanced.
- Frontend visibility is not a security layer.

## Current Baseline

URIester currently has a fixed Docker host list:

- CT110 `infra`;
- CT111 `webapps`;
- CT112 `media`;
- CT113 `immich`.

The install planner encodes URIester placement policy directly in
`app/install_planner.py`. CT113 is protected by a hard-coded rule. Current
baseline behavior is useful but conflates host identity, capability and policy.

## Target Host Model

A host record conceptually has four independent kinds of information:

- Identity: provider, stable provider ID, display name, node, VMID/CTID,
  network addresses and labels.
- Observed capability: Docker, Compose, SSH, wrappers, storage roots, network
  features, LXC features, snapshot support and provider-specific abilities.
- Policy: access class, allowed operations, placement eligibility and
  administrative constraints.
- Runtime state: current availability, last seen time, health, inventory and
  recent errors.

This document does not define a final schema. It defines the separation that
future schemas must preserve.

## Host Policies

### managed

Managed hosts may be used for supported lifecycle operations and app
management operations when capabilities and requirements match:

- inventory;
- monitoring;
- existing app lifecycle;
- install;
- update;
- uninstall;
- app-level storage/project creation;
- supported protection operations.

Managed hosts are the only policy class that can be a candidate for installing
a new app. They still must satisfy app requirements and host capabilities.

### limited

Limited hosts may expose inventory and explicitly authorized lifecycle actions
for existing apps. By default they must not allow:

- installing new apps;
- uninstalling apps;
- changing host configuration;
- preparing the host as managed;
- implicit placement.

Limited hosts may be useful for imported existing apps, migration staging or
read-mostly environments with a small explicit lifecycle allowlist. They are
not candidates for installing new apps, in either smart placement or Advanced.

The first implementation accepts only `start`, `stop` and `restart` in that
explicit allowlist. Update, uninstall, installation and host preparation stay
forbidden for limited hosts.

### readonly

Readonly hosts allow only read operations:

- inventory;
- monitoring;
- health/status;
- logs only if the configured policy treats logs as read access.

Readonly hosts must reject every write operation in the backend. They must not
appear as smart or Advanced install placement candidates.

Inventory, runtime status and logs are treated as read operations in the first
implementation so an imported readonly application remains observable.

## Capability Examples

Capabilities are discovered or configured facts such as:

- Docker daemon reachable;
- Docker Compose available;
- SSH reachable;
- restricted wrappers installed;
- sudo policy configured for wrappers;
- storage root exists and is writable;
- Proxmox snapshot available;
- vzdump backup available;
- LXC nesting enabled;
- required Docker capabilities available;
- required host mounts available;
- network inspection available.

Capability does not grant permission. A readonly host can have Docker and
Compose capabilities and still reject writes.

## Authorization Flow

Every mutating backend endpoint should conceptually follow this order:

1. Resolve the target resource and provider.
2. Resolve current site policy for the target.
3. Resolve required capability for the requested operation.
4. Reject if policy forbids the operation.
5. Reject if capability is missing.
6. Execute through the provider/wrapper.
7. Record operation state and refresh inventory when appropriate.

Frontend controls should call an authorization-aware backend. Hiding a button
is helpful UX but cannot be the only enforcement.

## Implemented Scope

- Host policies and limited-host allowlists are persisted in SiteConfig.
- Placement consumes policy plus capabilities and excludes limited/readonly.
- Backend lifecycle endpoints enforce policy before execution.
- Application payloads expose decisions and denial reasons to the UI.
- Managed, limited and readonly behavior has regression coverage.

## Future Work

- Add a guided import flow for existing limited/readonly app hosts.
- Generalize policy enforcement beyond Docker application lifecycle to future
  provider-specific write surfaces as they are introduced.

## Open Questions

- Whether later versions need policy inheritance from provider, node or group
  levels in addition to the current explicit host-level policy.


## Application management policy

Managed App Hosts expose an operator-controlled application policy in the Containers detail view:

- `readonly` — inventory/monitoring only; no Apps write actions.
- `limited` — inventory plus supported application updates only.
- `managed` — full supported application lifecycle, including install/update/uninstall when host capabilities allow it.

Containers is the authoritative place to change this policy. Apps consumes backend authorization and must not bypass it. A full-management host with managed storage may additionally be selected as the single default Discover installation target. Restricting that host automatically clears the default.
