# ADR 0004: Support Managed, Limited And Readonly Host Policies

Status: Accepted

## Context

The generic product must safely represent hosts with different trust levels.
Some hosts are fully managed app targets. Others may only expose inventory or
limited lifecycle operations.

## Decision

The product supports at least these host policies:

- `managed`: lifecycle and install/update/uninstall operations are allowed
  according to capabilities and policy.
- `limited`: only explicitly authorized operations on existing apps are
  allowed; install, uninstall and host changes are forbidden by default.
- `readonly`: no writes are allowed; only inventory, monitoring and read
  operations may run.

Only `managed` hosts can be candidates for installing a new app. `limited` and
`readonly` hosts are never install placement candidates, including through
Advanced.

## Consequences

- Backend authorization must reject forbidden writes.
- Placement planners must filter by policy before returning candidates; install
  placement returns only compatible `managed` hosts.
- Frontend controls must show blocked states but cannot be the security layer.
- Policies must persist across application restart.

## Baseline Conflict

The baseline has a hard-coded protected CT113 but no generalized managed,
limited or readonly policy model.

## Open Follow-up

The initial UI for editing policy is future work.
