# ADR 0011: Initial Setup Onboarding State Machine

Status: Accepted

## Context

Fresh installs now boot with an empty persistent Site Configuration and a
backend-only provider credential store. The product needs an integrated first
run flow so an administrator can connect Proxmox without editing `.env`,
Compose, JSON or runtime files manually.

## Decision

The backend is the authority for setup state. The SPA asks
`/api/setup/status` before rendering provider-dependent views.

The setup status contract distinguishes:

- fresh or incomplete setup;
- Proxmox configured and active;
- provider configuration with a missing credential reference target;
- configured provider currently unavailable;
- invalid Site Configuration;
- unsupported Site Configuration schema.

Invalid or unsupported Site Configuration is a recovery state, not a fresh
install. The onboarding UI must not silently overwrite it with an empty config.

Initial onboarding covers only the Proxmox provider. Completion means the
Proxmox provider has non-secret configuration in Site Configuration and an
active backend credential reference. It does not mean Docker, TrueNAS, NPM,
Managed App Host preparation or discovery are configured.

Credential validation and persistence remain separate operations:

1. the user enters Proxmox URL, user/realm, token ID, token secret and TLS
   verification preference;
2. the UI calls validation only;
3. validation does not persist credentials;
4. the UI allows save only while the validated input is still current;
5. save persists the secret in the backend credential store and stores only
   non-secret config plus SecretRef in Site Configuration.

Secrets are never returned by setup status, validation, save responses or
health responses. The browser must not store provider secrets in
`localStorage` or `sessionStorage`, and the token field is cleared after save
success or failed save.

## Consequences

- A fresh install opens directly into onboarding instead of a broken empty
  infrastructure view.
- Recovery states are explicit and non-destructive.
- Phase 2.4 does not perform discovery or host management.
- Phase 2.5 remains responsible for a systematic provider degradation audit
  across legacy screens.

## Open Follow-up

- General Settings and token rotation UI remain future work.
- TrueNAS, NPM and Docker onboarding remain future work.
- CA/certificate import for Proxmox TLS remains future work.
