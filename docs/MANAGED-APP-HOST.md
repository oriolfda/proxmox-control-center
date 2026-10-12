# Managed App Host

A Managed App Host is a host prepared for Control Center to install and manage
Docker Compose applications safely.

## Approved Decisions

- Preparing a Managed App Host is an explicit administrative operation.
- Host preparation is separate from installing an application.
- Installing one app must not silently modify Proxmox/LXC host configuration.
- Preflight must detect Docker, Compose, SSH, storage, wrappers, permissions
  and required LXC features.
- The administrator must see proposed host-level changes before applying them.
- Three preparation paths must be documentable: automatic, assisted and
  manual/AI.

## Current Baseline

URIester assumes managed Docker hosts already exist. The backend expects:

- SSH access as `controlcenter@{host.ip}`;
- restricted wrapper commands in `/usr/local/sbin`;
- passwordless `sudo -n` for the wrappers;
- Docker and Docker Compose availability;
- configured storage roots for managed apps;
- known CT IDs, IPs and roles.

The baseline does not implement general host preparation. It calls wrappers
during app install/update/uninstall and assumes they are present.

## Target Responsibilities

Managed App Host preparation is responsible for making a host eligible for app
installation. It may validate or configure:

- Docker engine;
- Docker Compose;
- SSH access;
- restricted command wrappers;
- sudo rules for wrappers;
- storage roots;
- filesystem permissions;
- network requirements;
- LXC features such as nesting and required capabilities;
- optional provider-specific protection mechanisms.

Preparation must remain distinct from app install. An app install may create
app-level directories, Compose files, Docker networks, generated secrets and
application credentials. It must not opportunistically change LXC features,
sudo policies or host-level Docker installation.

## Preparation Modes

### automatic

Automatic preparation applies supported host-level changes through providers
after presenting the plan to an administrator. This mode requires the product
to have enough authority and provider support to make the changes safely.

### assisted

Assisted preparation produces exact steps, checks and commands for the
administrator to run, then verifies the result. The product guides the work but
does not directly perform every privileged change.

### manual/AI

Manual/AI preparation documents the required end state and lets an
administrator or external assistant perform the host changes. Control Center
then runs preflight verification and records capability/policy if the host
passes.

## Preflight Outcomes

Preflight should return a human-readable result with categories:

- ready: host already satisfies requirements;
- missing capability: technical prerequisite missing;
- missing permission: capability exists but policy/credentials/wrappers do not
  authorize Control Center;
- unsafe: detected state would make preparation risky;
- unsupported: provider cannot prepare this host automatically.

Exact API response shape is future implementation work.

## Managed Host Contract

A host is eligible for managed placement only when:

- host policy is `managed`;
- required capabilities are present;
- required wrappers or provider operations are available;
- storage policy is resolved;
- credentials are stored as backend credential references;
- the backend can enforce authorization.

`limited` and `readonly` hosts are not eligible for installing new apps. This
restriction applies to both smart placement and Advanced placement.

## Future Work

- Define preflight checks for Proxmox LXC hosts.
- Define wrapper installation and verification contract.
- Define storage root validation.
- Define automatic and assisted preparation UX.
- Decide how prepared-host state is persisted.
- Add tests that app install never performs hidden host preparation.

## Open Questions

- Whether first implementation supports automatic preparation or starts with
  assisted/manual verification.
- How to express LXC feature changes in a provider-neutral plan.
- Whether wrapper binaries are product artifacts, generated scripts or
  externally installed packages.
