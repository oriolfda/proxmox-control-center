# ADR 0012: Managed App Host Preparation And Readiness

Status: Accepted

## Context

Proxmox discovery proves that a CT or VM exists. It does not grant PCC write
authority and does not prove that the guest can safely run the Apps lifecycle.

## Decision

Managed App Host setup is a five-stage operation: selection, read-only
preflight, explicit plan, confirmed preparation and independent revalidation.

The stable resource identity is `proxmox:<node>:<type>:<vmid>`. Discovery state
is never persisted as `managed`. Only a successful post-preparation preflight
may register a `SiteHost` with `managed` policy and a versioned
`managed_app_host` readiness document.

Temporary administrative SSH credentials remain request/task memory only. PCC
pins the confirmed SSH host key, provisions a dedicated key, stores its private
half in Credential Store and persists only its SecretRef in SiteConfig.

Guest writes are implemented by idempotent, validated scripts. Docker's
official APT signing-key fingerprint is checked before its repository is used.
PCC installs a dedicated `controlcenter` identity with sudo access only to
argument-validating lifecycle wrappers. It does not add that identity to the
`docker` group.

Each missing prerequisite is classified independently as `automatic`,
`manual` or `blocker`. Missing configuration is not itself an incompatibility.
The primary UI explains the operational outcome in human terms; endpoint,
privilege and configuration details remain available as advanced information.

For a local LXC, PCC may update the `features` field through
`PUT /nodes/{node}/lxc/{vmid}/config` when its token has
`VM.Config.Options`. The current configuration `digest` prevents a stale plan
from overwriting a concurrent change. PCC preserves unrelated feature flags,
adds `nesting=1` and also `keyctl=1` for an unprivileged container. A running
container is rebooted only when that restart is shown in, and explicitly
authorized with, the preparation plan. Rollback restores the previous feature
set only when the value still matches PCC's applied value.

Proxmox does not expose an LXC guest-exec REST endpoint. `pct exec` is a node
CLI, not an operation available to the existing API token. Therefore a fresh
LXC without remote administration uses an assisted bootstrap: PCC generates an
ephemeral SSH key in memory and an exact, inspectable `pct exec` command for
the administrator to paste in the named Proxmox node shell. The command creates
a temporary `pcc-bootstrap` identity whose sudo rule is limited to `/bin/sh -s`.
PCC then installs the permanent restricted identity and removes the bootstrap
identity. The ephemeral private key is never returned, logged or persisted.

QEMU VMs are a separate path. Proxmox exposes QEMU Guest Agent `exec`, but it
requires a working guest agent and `VM.GuestAgent.Unrestricted`. PCC does not
grant that broad privilege in its default role. A VM without a previously
authorized channel therefore remains an assisted/manual prerequisite rather
than borrowing the LXC bootstrap model.

## Consequences

- `limited`, `readonly` and protected hosts are rejected by backend policy.
- A failed or interrupted preparation never becomes a placement candidate.
- Setup resumes by deriving readiness from SiteConfig and rerunning preflight;
  no independent completion flag exists.
- The default PCC Proxmox role includes `VM.Config.Options` for the explicit
  LXC feature action, but not `VM.GuestAgent.Unrestricted`.
- More than one managed host can be registered without changing the schema.
- Rollback removes PCC access, wrappers and empty PCC storage, but intentionally
  preserves Docker packages, its verified APT repository and user data.
