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
- Four outcomes must be explicit and ordered: automatic, deterministic
  copy/paste assistance, manual UI guidance and incompatible.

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

Assistance follows a strict preference order:

1. automatic execution when PCC has the required provider permission/channel;
2. an exact copy/paste command when PCC knows the deterministic safe change;
3. UI/manual instructions only when the change cannot be expressed safely as
   a command;
4. incompatible only when no safe supported path exists.

The UI must distinguish instructions generated, action claimed by the user and
result verified by PCC. A successful-looking state is never shown before a
real provider or guest verification. Every state exposes one `next_action`;
completed action areas are replaced rather than accumulated vertically.

Actions whose actor is the administrator and whose tone requires attention
are rendered inside the same amber action area as their explanation and exact
instructions. The global workspace footer remains navigation/status chrome and
must not compete with that current action. Copy controls use the secure-context
Clipboard API when available and an in-page selection fallback on HTTP; copy
success and failure are reported inline without browser dialogs or command
logging.

### manual/AI

Manual/AI preparation documents the required end state and lets an
administrator or external assistant perform the host changes. Control Center
then runs preflight verification and records capability/policy if the host
passes.

## Preflight Outcomes

Preflight returns a human-readable result with remediation categories:

- `automatic`: PCC can apply the missing prerequisite safely after the exact
  plan is confirmed;
- `manual`: PCC cannot apply it with the available provider boundary or
  permission, so the UI gives exact instructions and a recheck action;
- `blocker`: a genuine incompatibility or unsafe state prevents preparation;
- ready: the prerequisite already passes.

An absent prerequisite is not automatically a blocker.

Checks also expose `depends_on` and `blocked_by`. When guest inspection depends
on a missing administrative channel, architecture, OS, Docker, Compose,
lifecycle, storage, permissions and free-space checks are `deferred`; they are
not independent warnings. `next_action` identifies the single user decision
that advances the workflow. The default UI summarizes passed, deferred,
preparable and genuinely incompatible checks, while preserving every
individual result under progressive technical disclosure.

## Local Proxmox LXC

PCC can automatically merge required LXC features through the Proxmox API when
the token has `VM.Config.Options`. It uses the configuration digest, preserves
unrelated flags and discloses any required reboot in the confirmed plan.

When PCC can inspect the LXC configuration but lacks `VM.Config.Options`, the
same merge is rendered as a copy/paste assisted action for the Proxmox node
shell. The command reads the current `features` value at execution time,
replaces or appends only `nesting=1` and (for unprivileged containers)
`keyctl=1`, preserves every unrelated feature, writes the merged value and
verifies it. `Options → Features` remains a secondary manual alternative.
PCC then re-reads Proxmox; if a running container must restart, restart becomes
the sole next action and is independently verified before guest inspection
continues.

Restart verification is automatic: the wizard polls Proxmox until the restart
transition completes, then waits for the restricted guest channel and resumes
preflight. A retry control is only presented after a real timeout or error, and
the backend keeps restart requests idempotent.

The Proxmox REST API has no LXC guest-exec endpoint. A virgin LXC therefore
uses an assisted bridge when no remote channel exists: PCC generates a
short-lived key and a transparent command for the administrator to paste in
the Proxmox node shell. That command establishes a temporary bootstrap
identity; PCC replaces it with its restricted permanent identity and removes
the temporary key, sudoers entry, user, group and home through the permanent
restricted identity after preparation succeeds. Cleanup is idempotent and does
not remove the permanent `controlcenter` identity. This is a manual category because the administrator must
cross the unavailable API boundary, not a blocker.

## Wizard Presentation

The macro flow is Host → Preflight → Plan → Preparation → Validation. The full
candidate grid belongs only to Host; later steps show a compact selected-host
summary and only allow changing host while no operation is active. Preflight
also exposes a small state-derived micro flow (access, provider requirements,
inspection) so consecutive assisted actions visibly advance without turning
the body into a history log.

Once preparation starts, its persisted session is the primary screen. The
phase tracker (authorization, provider/LXC, restricted access, runtime,
storage, validation and registration) reflects the real session states and is
polled until completion. The confirmed plan and rollback details remain
available under progressive disclosure.

Installed Apps is intentionally derived only from authorized Managed App
Hosts. Discovering an unmanaged Docker endpoint does not make its containers
part of Installed Apps; an empty newly prepared host therefore correctly
reports zero installed apps.

## QEMU VM

QEMU Guest Agent offers an exec API only when the agent is installed, enabled
and the token has `VM.GuestAgent.Unrestricted`. The default PCC role does not
include that privilege. VM bootstrap is therefore provider-capability driven
and may require an existing temporary administrative channel. PCC does not
apply the LXC `pct exec` procedure to VMs.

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

## Implemented Scope

The first implementation now includes:

- Proxmox LXC candidate classification and read-only preflight;
- explicit automatic, assisted and blocker outcomes with one next action;
- deterministic LXC feature merge, verification, restart handling and guarded
  rollback;
- assisted bootstrap for a virgin LXC and a permanent restricted SSH identity;
- versioned product wrapper assets, sudo policy and storage-root validation;
- persisted preparation sessions with live progress and postflight validation;
- atomic Managed App Host registration only after successful revalidation;
- backend enforcement that app placement accepts only prepared managed hosts;
- regression coverage proving that app install does not perform hidden host
  preparation.

## Remaining Scope

- Define the exact QEMU guest-channel response shape and assisted flow.
- Extend the provider-neutral preparation model when additional hypervisors or
  non-Debian guest families are supported.

## Managed-host runtime reconciliation

A host can remain a valid Managed App Host while PCC itself evolves. PCC therefore
tracks the management runtime separately from application policy and application
inventory.

The Containers detail is the authority for this state. PCC compares the hashes of
its restricted wrappers/helpers on the guest with the assets shipped by the running
PCC version. A mismatch is reported as a management-runtime update; it is not an
application update and does not change Docker, Compose projects, application data,
or the host's application-management policy.

Runtime replacement requires host-level privilege. PCC must not make the
`controlcenter` identity able to rewrite executables that it can later run through
sudo, because that would turn restricted management access into root-equivalent
access. For an existing host, PCC therefore presents an explicit PVE-side command
that replaces only PCC-owned runtime files and revalidates the restricted sudoers
rule. PCC then verifies the installed asset hashes through the managed SSH identity.

This deliberately keeps capability, policy, and runtime health separate:

- capability: what the host can technically support;
- policy: what PCC is allowed to do with applications on that host;
- runtime health: whether PCC's own restricted management components match the
  currently running PCC version.
