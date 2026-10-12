# ADR 0003: Separate Capability From Policy

Status: Accepted

## Context

Discovery can prove that a host technically supports an operation. It does not
prove that Control Center is allowed to perform that operation.

The URIester baseline currently mixes capability and local policy in placement
rules and hard-coded protected host behavior.

## Decision

Capability and policy are distinct:

- Capability means what a host can technically do.
- Policy means what Control Center is authorized to do.

The backend must evaluate both before any write. Discovery may update
capabilities, but it must not grant policy.

## Consequences

- A host with Docker and Compose can still be readonly.
- Installing a new app requires technical compatibility and `managed` policy.
  `limited` and `readonly` hosts are not install placement candidates.
- UI state may reflect allowed operations, but backend enforcement is
  authoritative.
- Tests must cover policy denial even when capability exists.

## Baseline Conflict

The baseline's CT-specific planner currently treats placement suitability and
protected state as code constants. These must become configured policy plus
discovered/configured capability.

## Open Follow-up

Policy granularity for limited hosts remains future design.
