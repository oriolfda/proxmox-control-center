# PCC — Guide for development agents

Read [AGENTS.md](AGENTS.md) first. It is the authoritative agent constitution; this guide supplements it, never overrides it. Read [README.md](README.md), [docs/INSTALL.md](docs/INSTALL.md) and the relevant implementation before changing behavior.

## Product and architecture

PCC is a portable self-hosted web control plane for Proxmox and associated Docker, SSH, TrueNAS and Nginx Proxy Manager providers. It has Overview widgets, Containers, Apps/Discover, Network, Disks, Proxy/Domains, Backups, Projects and Settings. Apps and Projects are separate concerns. Default Deployer handles native project deployment; do not assume optional external orchestration is installed. Preserve existing behavior and distinguish implemented features from planned components.

Core logic must not encode infrastructure identity: no fixed node name, CT ID, IP address, storage name, SSH username, project name or local site path. Discover from provider APIs and explicit site configuration. Installation-local preferences and credentials must remain persistent and separate from code. The lab topology in the QA handoff is a test fixture only.

## Installation contract

Read install.sh, installer/proxmox_bootstrap.py and installer/pcc_installer.py. The entry point distinguishes target PVE node bootstrap from a complete checkout on a Docker host. Proxmox bootstrap requires root on the target local node; new CTs are unprivileged Debian 12/13 with nesting/keyctl. Existing CTs must be running; reuse healthy Docker and Compose without package or LXC changes. For compatible Debian CTs without Docker, explicitly approve preparation using signed Docker repositories; reject partial/unhealthy Docker. Never silently change existing LXC features. Respect storage, network and resource constraints and explicit confirmation.

Resolve source ref to immutable commit; use installation-owned state for safe resume. Preserve port, Compose instance identity, .env and data on resume; refuse unknown directories and completed installs on the bootstrap path. Never destroy guests or prune unrelated Docker resources. Local checkout installation requires working Docker/Compose and supports preflight, explicit port and instance name. A distinct directory, port and Compose project name are needed for isolated instances on one Docker host.

Initial web setup is distinct from deployment. Do not bypass onboarding by embedding site credentials. Keep main release instructions separate from qa until promotion is verified.

## Wizards and authorization

- Proxmox automatic bootstrap: temporary admin credentials in memory only, dedicated service identity, role and scoped API token. Manual path accepts appropriately scoped credentials. Lab role PCCOperator: Datastore.Audit, Sys.Audit, VM.Audit, VM.Config.Options, VM.PowerMgmt. Inspect actual ACLs/token privileges; do not expand permissions merely to pass a test. Validate identity collision and preserve existing tokens when multiple PCC instances are configured.
- SSH setup: generate/select an identity, discover and verify the host key, authorize public key on target with explicit administrator action, test connectivity and capabilities. Private keys remain in protected credential storage. Never silently accept unknown/changed host keys or disable verification. Explain SSH service prerequisites.
- Apps host preparation: separate explicit administrative operation; validate Docker/Compose, restricted command transport, storage and permissions. Existing independent Docker containers and Compose apps are legitimate; lifecycle dispatch must reflect deployment type. No implicit promotion from discovery to managed.
- Network: explicit SSH access to the selected network host. Preserve live traffic updates while isolating long-running speed-test state.
- TrueNAS external storage: SSH identity and read access are used for observed ZFS discovery. Provider health must reflect the actual configured transport and distinguish partial capability. Do not invent an API-key prerequisite for this SSH path.
- NPM, projects and other integrations: explicit endpoint, credential reference and capability/policy checks as implemented. Optional providers must not block base onboarding.

Host policy is enforced on the backend: managed can perform supported lifecycle and placement; limited can perform permitted routine lifecycle and supported updates but not placement or host configuration; readonly never writes. Discovery is not authorization. Never return secrets to the browser or logs. Runtime UI may use HTTP in a controlled lab; production credentials require trusted HTTPS.

## Development and validation

Work directly on GitHub qa in focused commits. Inspect actual files, make the smallest coherent correction, preserve five-language i18n (en/ca/es/gl/eu), user titles, external catalog text, technical identifiers and persistent configuration. Use integrated dialogs and retain asynchronous session/progress semantics. Keep CI proportionate: test the changed contract and regressions, do not add unrelated frameworks or exhaustive redundant suites. Report commit URL and actual CI status; never claim an unexecuted test passed.

QA changes sync to Forgejo and deploy to T01 in the established workflow. Validate CI, T01 UI and relevant lab cases before user-approved promotion to main/P01. Never touch production or use its credentials for tests. Keep test fixtures separate. Use disposable lab for interruption/resume or destructive scenarios. No force pushes, secrets, generated runtime state or unrelated modifications. If a capability cannot be verified, state the limitation.

## Current QA baseline

On 2026-12-08, commit 58711cc823d25520185c906b2e42eb10965275cd was installed successfully in all three Proxmox modes. Initial web UI was accessible in all three. Full provider onboarding was exercised on the newly created CT only. Functional defects remain; see [QA installer handoff](docs/QA_INSTALLER_HANDOFF.md). Do not declare release readiness until required corrections and functional regression tests pass. Nginx post-install preservation and multi-instance identity behavior still require confirmation.
