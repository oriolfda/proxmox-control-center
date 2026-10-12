# Security Model

This document records the target security model for Proxmox Control Center.

## Approved Decisions

- Proxmox uses a dedicated API token, not root/password authentication.
- Provider credentials and secrets are entered into the backend, validated and
  stored securely.
- The backend must not return secret values to the browser.
- Docker host access may use SSH keys and restricted wrappers.
- Backend authorization enforces policy.
- Discovery does not grant write permission.
- Runtime state and generated credentials must not be committed.
- Console output must not leak secrets.

## Current Baseline

The baseline already uses Proxmox API token environment variables and redacts
install console private values. It stores app secrets under `/app/data` with
restricted permissions and uses SSH keys mounted into the main container.

Current gaps:

- provider credentials are environment/mount driven rather than modeled as
  credential references in site configuration;
- backend policy enforcement is not yet generalized;
- SSH host/user/key paths are hard-coded;
- NPM database access is a fixed bind mount;
- Proxmox host SSH operations use root in baseline network flows.

## Credential Principles

- Credential values are backend-only.
- Browser APIs may expose presence, validation status, credential label and
  last validation metadata, but not secret values.
- Site configuration references credentials by stable reference, not by value.
- Logs and consoles must redact known secret values and generated private
  material.
- Rotating a credential should not require changing Core code.

## Provider Access

### Proxmox

Proxmox provider access uses a dedicated API token with scoped permissions.
Root/password login is not a product design target.

SSH access to a Proxmox host, where needed, is a separate capability and must
be controlled by site policy. The long-term product should prefer API access
where the API is sufficient.

### Docker Hosts

Docker host access may use SSH keys and restricted wrappers. Wrappers limit the
operations that Control Center can perform and are the preferred boundary for
privileged host actions.

### TrueNAS

TrueNAS is optional. Its credentials and endpoint must be provider
configuration, not Core constants. The product must continue to function when
TrueNAS is absent.

### Nginx Proxy Manager

NPM starts as a separate provider preserving current read-only inventory and
health behavior. Any future write capability must have separate policy and
credential handling.

## Authorization Model

Authorization decisions are made before mutation:

- requested operation;
- provider and target resource;
- current host/app policy;
- required capabilities;
- credential availability;
- operation-specific constraints.

If authorization fails, the backend returns a blocked result and must not rely
on frontend hiding.

## Secrets And Runtime State

These must remain runtime data:

- provider credentials;
- SSH private keys;
- generated application secrets;
- session journals;
- protection manifests;
- rollback state;
- console logs and diagnostics;
- NPM database contents;
- generated Compose files.

## Future Work

- Introduce a credential reference store or integrate with an existing backend
  secret store.
- Move `.env` and mounted key assumptions behind provider configuration.
- Add backend authorization middleware/helpers for write operations.
- Audit every existing mutating route against managed/limited/readonly policy.
- Add tests that secrets are never returned to browser responses.

## Open Questions

- Exact secret storage backend for the generic product.
- Whether Proxmox SSH should remain part of the Proxmox provider or be a
  separate host-exec provider.
- Minimum Proxmox token permissions for each operation.
