# ADR 0002: Use Dedicated Proxmox API Token

Status: Accepted

## Context

Control Center needs Proxmox access for inventory, resource lifecycle, storage
and protection operations. A generic product must avoid root/password
authentication as its primary Proxmox integration.

The baseline already uses Proxmox API token environment variables.

## Decision

The Proxmox provider uses a dedicated Proxmox API token. The product does not
use root/password authentication for Proxmox API access.

Credential values are entered and stored in the backend. Site configuration
references credential records and does not contain secret values.

## Consequences

- Proxmox credential setup must support token validation.
- Browser APIs must not return token secrets.
- Documentation and setup flows should ask for a token with the minimum
  practical permissions.
- Any Proxmox SSH access is a separate capability and must not be confused with
  API token access.

## Baseline Conflict

The baseline uses API token variables but also uses SSH as `root` to a fixed
Proxmox host for network operations. The generic architecture must separate
those access mechanisms and policy decisions.

## Open Follow-up

Minimum Proxmox token privileges per operation still need to be defined.
