# ADR 0010: Backend-Only Provider Credential Store And SecretRef Model

Status: Accepted

## Context

The generic Proxmox Control Center must configure providers without committing
secrets to source, storing them in Site Configuration, requiring `.env`, or
returning secret values to the browser.

Phase 2.2 made Site Configuration persistent and empty by default. Phase 2.3
adds the backend-only credential layer needed for provider setup.

## Decision

Provider secrets are stored in a backend-only local credential store. Site
Configuration stores only non-secret provider configuration and opaque
credential references.

Secret references use the stable form:

```text
credential:<provider>/<name>
```

For the initial Proxmox integration, Site Configuration may store non-secret
fields such as URL, user identity, token ID, TLS options and
`credential_ref`. The token secret is stored only in the credential store.

The local credential store lives under persistent runtime data and uses
restrictive filesystem permissions:

- directories: `0700`;
- credential files: `0600`.

Writes use temporary files plus atomic replacement.

The browser-facing API may return configuration status, credential reference,
validation status and non-sensitive timestamps or labels. It must not return
secret values in GET, POST, PUT or DELETE responses.

## Env Compatibility

Legacy/development `PVE_*` variables remain supported as a fallback when no
persistent Proxmox provider configuration is active.

Persistent Site Configuration plus credential store takes precedence. Env
secrets are never automatically persisted.

## Consequences

- Providers can resolve credentials by SecretRef without knowing file paths.
- Missing credentials leave the application healthy and the provider
  explicitly not configured or unavailable.
- Invalid Proxmox credentials are validated before activation and are not
  marked active.
- Credential rotation replaces the backend secret while keeping the same
  SecretRef.
- Proxmox activation snapshots the previously active credential before
  rotation and restores it if Site Configuration persistence or activation
  fails, so a failed rotation does not silently lose the previous secret or
  leave mismatched provider identity.

## Security Limits

The local store relies on filesystem permissions and process isolation. This
is not encryption at rest and must not be described as such.

## Baseline Conflict

The URIester baseline reads Proxmox token values from environment variables at
startup. That remains available only as compatibility fallback, not as the
generic product's primary credential model.

## Open Follow-up

- Visual onboarding remains Phase 2.4.
- SSH key provisioning remains future work.
- TrueNAS, NPM and Docker provider credentials remain future work.
- External vault integration remains out of scope.
