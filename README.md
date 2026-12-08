# PCC — Product overview and installation

Proxmox Control Center (PCC) is a self-hosted web control plane for Proxmox VE and associated services. It is designed for independent Proxmox installations, with configurable providers and no site-specific infrastructure assumptions.

## What PCC does

- Overview: configurable widgets for infrastructure health, resources, storage, network, backups and deployments.
- Containers: inventory of Proxmox VMs and LXCs, status, resource usage and supported power operations.
- Apps and Discover: inventory and manage Docker applications on explicitly authorized hosts; discover and install supported applications, inspect logs, update and uninstall according to policy.
- Network: interface and bridge information, traffic and speed tests through configured SSH access.
- Disks: Proxmox storage and disk inventory plus external TrueNAS/ZFS information.
- Proxy / Domains: integration with Nginx Proxy Manager when configured.
- Backups: coverage, schedules, history and destinations; monitoring is not a guarantee of recoverability.
- Projects: separate source/deployment lifecycle with QA and production environments; distinct from Apps.
- Settings: providers, infrastructure, SSH identities, features, preferences and deployment configuration.

Not every feature is available before its provider and host permissions are configured. VM running status is not a guarantee that a guest service is ready.

## First installation

The current installer has three interactive Proxmox paths, validated on QA on 2026-12-08: create a new CT, reuse an existing Docker CT, or prepare an existing compatible Debian CT without Docker. QA installation and the initial web wizard worked in all three modes; remaining functional defects are tracked in [the QA handoff](docs/QA_INSTALLER_HANDOFF.md).

On the **target Proxmox node**, as root, download, inspect and run:

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/qa/install.sh -o install.sh
less install.sh
bash install.sh --ref qa
```

QA is a development branch. For a released installation use the main entry point only once the installer has been promoted and verified there; do not assume QA features are already in main.

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/main/install.sh -o install.sh
bash install.sh
```

| Mode | Behavior |
|---|---|
| New CT | Choose free ID, hostname, active storage, Debian 12/13 template, bridge, DHCP or static IPv4, CPU, RAM, disk and port. Creates an unprivileged CT with nesting/keyctl and prepares Docker Engine and Compose v2. |
| Existing CT with Docker | Select a local running compatible CT. Reuse healthy Docker and Compose; do not change packages or LXC settings. |
| Existing CT without Docker | Select a running compatible Debian 12/13 CT with required LXC features already enabled. Explicitly approve Docker preparation; existing LXC configuration is not changed. |
| Complete checkout on Linux Docker host | Run ./install.sh from the repository. Docker Engine and Compose v2 must already work. See the installation guide for explicit ports, instance names, preflight and non-interactive options. |

The default UI port is 8080 when free; automatic selection can use another port (8081 was validated). The Proxmox bootstrap installs to /opt/proxmox-control-center, pins the source commit, checks health, and prints the URL. It refuses unknown directories and completed installs; only installer-owned incomplete state can be resumed. It does not destroy CTs. See [INSTALL.md](docs/INSTALL.md) for precise recovery and local Docker installation instructions.

## System and network requirements

- Proxmox bootstrap: root on the target local PVE node, working pct/pvesm/pveam and Python 3, access to suitable storage and network bridge, a free CT ID for a new CT, network/DNS access to source downloads, Debian repositories, Docker repositories and image registries.
- Docker host: usable Docker Engine and Compose v2; supported amd64 or arm64 for the local installer. Debian 12/13 for automatic Docker preparation. Existing CTs need compatible nesting/keyctl configuration. Partial or unhealthy Docker is rejected.
- Allow at least 2 GiB free disk for the local initial build/runtime per installer documentation; actual build, logs and data can require more. Prefer the tested new CT defaults of 2 CPU, 2 GiB RAM and 16 GiB disk; smaller CT success is not a supported minimum or capacity guarantee. Monitor real thin-pool usage.
- Browser access to the selected PCC TCP port, PCC connectivity to Proxmox HTTPS API (usually 8006), and SSH (usually 22) to hosts for features explicitly using SSH. Other provider endpoints depend on their configuration.
- Keep the UI on a trusted network and use HTTPS for credentials; do not expose an unsecured administrative UI publicly. Trust verified server certificates and SSH host keys; only disable TLS verification in a controlled environment when deliberately accepting a known self-signed certificate.

## Web onboarding and provider wizards

Installation of PCC itself is separate from preparing a managed app host and from installing an application.

1. Open PCC's printed URL. The Proxmox wizard offers automatic or manual setup. Automatic setup uses temporary administrative credentials to create a dedicated service identity, role and API token; the admin password is intended to remain in memory and be discarded. Manual setup uses appropriately scoped existing credentials. In the lab the role PCCOperator contained Datastore.Audit, Sys.Audit, VM.Audit, VM.Config.Options and VM.PowerMgmt. Do not grant blanket admin access for routine operations. Review actual ACLs and token permissions for your deployment.
2. Containers inventory becomes available after Proxmox configuration. Configure additional features as needed; discovery alone grants no permission.
3. Apps: explicitly prepare/select a Managed App Host via the wizard. Review Docker/Compose readiness, SSH identity and host trust, restricted remote commands, permissions, storage roots and policy. Existing Docker apps can be discovered. Managed, limited and readonly policies govern permitted actions; readonly and limited hosts are not placement candidates.
4. Network: configure an SSH identity for the relevant network host, verify the host key and authorize only necessary commands. This is optional for other features.
5. External storage / TrueNAS: enable its SSH service, choose host and user, create or select a PCC SSH identity, verify the server key, and authorize the public key for the required read operations. The lab confirmed pool inventory via SSH; provider status has a known inconsistency. Do not assume an API key is required for this SSH path.
6. Nginx Proxy Manager and projects: configure their own endpoints, credentials and policies where needed; they are not prerequisites for initial PCC installation.

Never commit credentials or runtime data. Use the credential store, preserve persistent data across updates, and keep identities and permissions scoped. Do not rerun automatic bootstrap on multiple instances against the same target until identity collision behavior is verified.

## Documentation and development

- [Installation and recovery](docs/INSTALL.md)
- [Agent product guide](README_AGENTS.md)
- [Agent constitution](AGENTS.md)
- [Installer QA handoff](docs/QA_INSTALLER_HANDOFF.md)

Development goes to qa; validate CI, disposable lab and T01 before approved promotion to main/P01. No production changes for testing. The installer does not automatically provision the optional Default Orchestrator; follow the current installation guide rather than assuming it does.
