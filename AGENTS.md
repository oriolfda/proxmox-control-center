# Proxmox Control Center — Agent Constitution

## Mission

Transform the URIester Control Center baseline into a portable, self-hosted
Proxmox Control Center that can be installed on different Proxmox environments
without embedding URIester-specific infrastructure assumptions.

The existing URIester Control Center is the functional and behavioral baseline.
Preserve working behavior unless an explicit architectural decision documents
why it must change.

## Repository roles

Three separate repositories exist and MUST NOT be confused:

### uriester-control-center

Production source.

OpenClaw has no access to this repository.

Never attempt to discover, access, modify, clone, fetch, push to, or derive
information from the production repository.

### reference-control-center

Immutable functional and behavioral reference.

Local path:

    ../reference-control-center

OpenClaw has READ-ONLY access.

Never modify files in this repository.
Never commit to it.
Never attempt to push to it.
Never use it as a development workspace.

Use it to compare behavior, implementation and UI when necessary.

Baseline commit:

    171e41444f9e469d263b33cae8cd5ba1b3d7050e

### proxmox-control-center

Development repository.

This is the ONLY Control Center repository OpenClaw may modify.

All generic-product development happens here.

It originated from the exact same baseline commit:

    171e41444f9e469d263b33cae8cd5ba1b3d7050e

## Fundamental rule

Do not redesign working functionality merely because another implementation
would be cleaner.

First preserve behavior.
Then separate site-specific assumptions from generic functionality.
Refactor incrementally and validate continuously against the reference.

## Target architecture

The product must separate:

1. Core
   UI, lifecycle, Discover, installer, updates, consoles, Apps, Containers,
   Network and common orchestration.

2. Providers
   Integrations such as Proxmox, Docker, TrueNAS and Nginx Proxy Manager.

3. Site configuration
   Discovered hosts, provider endpoints, credential references, storage,
   capabilities and administrative policies.

4. User preferences
   Language, display names, icons and presentation preferences.

Infrastructure identity must not be encoded in application logic.

Examples of forbidden product assumptions include fixed CT IDs, fixed IP
addresses, URIester-specific storage paths and special treatment based solely
on the current homelab topology.

## Discovery and trust

Discovery does NOT imply permission.

A discovered host or service is not automatically writable or eligible for
application placement.

Capability describes what a host technically supports.

Policy describes what Control Center is allowed to do.

These concepts must remain separate.

## Host access policies

The architecture must support at least:

### managed

Control Center may perform supported lifecycle operations and may
install/update/uninstall applications according to host capabilities and
policy.

Managed hosts may be candidates for Discover placement.

### limited

Control Center may inventory existing applications, perform routine lifecycle
operations (start/stop/restart), and apply supported application updates.
Installation, uninstallation and host-configuration changes are forbidden.

Limited hosts are never Discover placement candidates.

### readonly

No write operation is permitted.

Inventory, monitoring and other read operations may be allowed.

Readonly hosts must never be Discover placement candidates, including through
advanced placement options.

Backend authorization must enforce these rules. Hiding frontend controls is
not sufficient.

## Managed App Hosts

Preparing a host to become a Managed App Host is an explicit administrative
operation and is separate from installing an application.

Application installation MUST NOT silently modify Proxmox/LXC host
configuration.

Host preparation may validate or configure platform prerequisites such as:

- Docker
- Docker Compose
- SSH access
- restricted wrappers
- permissions
- storage roots
- required LXC capabilities/features

The administrator must be able to understand the proposed host-level changes
before they are applied.

## Installation principles

Use smart defaults first and advanced options when necessary.

The planner should automatically propose the most appropriate compatible
managed host.

Advanced placement may allow another compatible host, but MUST NOT bypass
backend host policy.

App installation may create app-level resources such as:

- project directories
- application storage
- Docker networks
- Compose configuration
- generated secrets
- application credentials

It must not opportunistically reconfigure the underlying Proxmox/LXC host.

## Secrets

Secrets must never be committed to Git.

Secrets must not be returned to the browser merely because they are stored by
the backend.

Preserve the existing secure secret reuse model.

Never log secrets in installation/update/uninstall consoles.

## Lifecycle

Preserve the complete lifecycle:

Discover -> Install -> Apps -> Start/Stop/Restart/Logs -> Update -> Uninstall

Long operations must retain session/progress/console semantics.

Cancellation and transactional rollback must remain supported where currently
implemented.

Deploy-only or one-shot containers must not be represented as final runtime
services.

## UI principles

Preserve the established URIester Control Center visual language and behavior
unless a documented product requirement changes it.

Do not use browser alert(), confirm() or prompt() dialogs.

Use integrated application dialogs.

Installation and uninstall consoles represent commands plus live stdout/stderr,
not merely application logs.

## Internationalization

The generic product must be designed for internationalization.

All user-visible application strings MUST be translated through i18n across every tab, widget, setting, dialog and wizard. Preserve internal identifiers, API values, configuration keys and functional behavior. CI must check translation coverage and relevant functional regressions.

Do not combine i18n work with unrelated behavioral refactors unless required.

## Development method

For every substantial change:

1. Inspect the current development implementation.
2. Compare with reference when behavior matters.
3. Identify site-specific assumptions involved.
4. Make the smallest coherent change.
5. Validate syntax/static checks.
6. Run relevant tests.
7. Validate behavior.
8. Compare against reference for regressions where applicable.
9. Commit a coherent change.
10. Continue only after the working tree is understood.

Do not accumulate large undocumented modifications.

## Git rules

Never rewrite the baseline history.

Do not force-push.

Prefer development branches and pull requests for substantial changes.

Keep commits focused and descriptive.

Never commit runtime data, credentials, secrets or generated session state.

## Safety

Never modify production infrastructure merely to make a development test pass.

Never use production as an autonomous test environment.

Destructive or host-level testing belongs in a disposable lab environment.

When a required test cannot safely be performed, document the limitation
instead of bypassing it.

## Definition of Done — host policy foundation

The host-policy foundation is not complete until tests demonstrate:

- managed: permitted lifecycle/install/update/uninstall operations work
- limited: permitted lifecycle operations work
- limited: forbidden host/application-management writes are rejected
- readonly: all writes are rejected by the backend
- readonly: read operations continue to work
- readonly: host never appears as a placement candidate
- advanced placement cannot bypass readonly policy
- policies survive application restart
- frontend state reflects backend authorization but is not the security layer

## Documentation is part of the product

Architectural decisions that constrain future work must be recorded in the
repository.

Do not rely on conversational memory for permanent project decisions.

When implementation changes an architectural assumption, update the relevant
documentation or ADR in the same development phase.

## Portable application installation

Derive installation behavior from declared service and mount contracts and
locally available runtime metadata. Do not branch on application names, image
brands, site paths, external lookups or a specific catalog provider. Test
policies with synthetic workloads and preserve existing host restrictions.

For fresh managed bind mounts, a private UID 0 directory is appropriate when
all consumers drop ALL capabilities without adding any back, at least one
writes, and every user resolves to numeric root or the empty Docker image
default. Check missing user declarations against the locally pulled image.
Keep legacy handling for mixed or unsupported contracts. Never repair existing
data recursively or grant extra capabilities to make an installation pass.
