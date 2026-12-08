# Proxmox Control Center (PCC)

[English](README.md) · [Català](README.ca.md) · [Español](README.es.md) · [Galego](README.gl.md) · [Euskara](README.eu.md)

Proxmox Control Center (PCC) is a self-hosted web control plane for Proxmox VE and associated services. It is designed for independent Proxmox installations, with configurable providers and no site-specific infrastructure assumptions.

## What PCC does

- **Overview:** configurable widgets for infrastructure health, resources, storage, network, backups and deployments.
- **Containers:** inventory of Proxmox virtual machines (VMs) and containers (CTs), including status, resource usage, applications running in each configured CT and supported power operations.
- **Apps and Discover:** discover and manage existing Docker applications on explicitly authorized hosts, browse available applications, install new applications, inspect logs, update and uninstall according to host permissions.
- **Network:** interface and bridge information, traffic monitoring and speed tests through configured SSH access.
- **Disks:** Proxmox storage and disk inventory plus external TrueNAS/ZFS information.
- **Proxy / Domains:** integration with Nginx Proxy Manager when configured.
- **Backups:** read-only monitoring of backup coverage, schedules, execution history and storage destinations. PCC does not manage or modify backup jobs.
- **Projects:** deploy your own software projects across test (QA) and production environments, with controlled validation and promotion between environments. Project deployment is independent of the Apps catalog and application management.
- **Settings:** providers, infrastructure, SSH identities, features, preferences and deployment configuration.

In this documentation, CT means Container (a Proxmox LXC container). Optional features become available when their required providers and permissions are configured.

## First installation

### Standard installation (main)

On the **target Proxmox node**, as root, download, inspect and execute the installer:

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/main/install.sh -o install.sh
less install.sh
bash install.sh
```

The main branch is the standard release channel. The initial Proxmox installer is currently available on qa and the main command becomes applicable once this installer has been promoted to main.

### Preview upcoming changes (qa)

Use the development branch if you want to test changes that have not yet been incorporated into main. Prefer a non-production environment for testing.

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/qa/install.sh -o install.sh
less install.sh
bash install.sh --ref qa
```

### Installation options

The interactive Proxmox installer offers three installation modes:

| Mode | Behavior |
|---|---|
| New CT | Choose a free ID, hostname, active storage, Debian 12/13 template, bridge, DHCP or static IPv4, CPU, RAM, disk and port. PCC creates an unprivileged CT with nesting/keyctl and prepares Docker Engine and Compose v2. |
| Existing CT with Docker | Select a local running compatible CT. PCC reuses a healthy Docker and Compose installation without changing packages or LXC settings. |
| Existing CT without Docker | Select a running compatible Debian 12/13 CT with required LXC features already enabled. PCC prepares Docker and Compose after explicit approval; existing LXC configuration is not changed. |

Alternatively, install from a complete repository checkout on a Linux host with working Docker Engine and Compose v2 using `./install.sh`. See [the installation guide](docs/INSTALL.md) for explicit ports, instance names, preflight and non-interactive options.

The default UI port is 8080 when free; automatic selection uses another available port if needed. The Proxmox bootstrap installs to `/opt/proxmox-control-center`, pins the source commit, checks application health and prints the URL. It refuses unknown installation directories and completed installs; only installer-owned incomplete state can be resumed. It does not destroy CTs. See [INSTALL.md](docs/INSTALL.md) for recovery instructions.

## System and network requirements

- **Proxmox bootstrap:** root on the target local PVE node, working pct/pvesm/pveam and Python 3, access to suitable storage and network bridge, a free CT ID for a new CT, and network/DNS access to source downloads, Debian repositories, Docker repositories and image registries.
- **Docker host:** usable Docker Engine and Compose v2; amd64 or arm64 for the local installer. Debian 12/13 for automatic Docker preparation. Existing CTs need compatible nesting/keyctl configuration. Partial or unhealthy Docker installations are rejected.
- **Resources:** allow at least 2 GiB free disk space for the local initial build/runtime; actual build, logs and data can require more. The new CT defaults are 2 CPU cores, 2 GiB RAM and 16 GiB disk. Monitor real storage usage, especially with thin provisioning.
- **Connectivity:** browser access to the selected PCC TCP port, PCC connectivity to the Proxmox HTTPS API (usually 8006), and SSH (usually 22) to hosts for features explicitly using SSH. Other provider endpoints depend on their configuration.
- **Security:** keep the UI on a trusted network and use HTTPS for credentials. Do not expose an unsecured administrative UI publicly. Verify server certificates and SSH host keys; only disable TLS verification when deliberately accepting a known, trusted self-signed certificate.

## Web onboarding and provider wizards

Installation of PCC itself is separate from preparing a managed app host and from installing an application. PCC provides guided configuration wizards so you can enable the features you need.

1. **Proxmox:** open the URL printed by the installer. The wizard offers automatic or manual setup. Automatic setup uses temporary administrative credentials to create a dedicated service identity, role and API token. The administrator password is designed to be held only in memory during this operation and discarded afterwards, not stored in configuration or logs. Manual setup uses appropriately scoped existing credentials. The dedicated PCCOperator role is designed around the privileges Datastore.Audit, Sys.Audit, VM.Audit, VM.Config.Options and VM.PowerMgmt. Review the actual ACLs and token permissions for your deployment rather than granting blanket administrative access for routine operations. If you have concerns about how PCC handles your Proxmox administrator password, ask your preferred AI assistant to inspect the publicly available source code, including the credential handling and bootstrap flow. Do not share your password with the AI assistant.
2. **Containers:** inventory becomes available after Proxmox configuration. Configure additional features as needed; discovery alone grants no permission.
3. **Apps:** explicitly prepare or select a Managed App Host through the wizard. Review Docker/Compose readiness, SSH identity and host trust, restricted remote commands, permissions, storage roots and policy. Existing Docker apps can be discovered. Managed, limited and readonly policies govern permitted actions; readonly and limited hosts are not placement candidates.
4. **Network:** use the wizard to configure an SSH identity for the relevant network host, verify the host key and authorize only necessary commands. This is optional for other features.
5. **External storage / TrueNAS:** enable the SSH service on TrueNAS and use the PCC wizard to choose the host and user, create or select an SSH identity, verify the server key, and authorize the public key for the required read operations. PCC uses this access to retrieve storage and ZFS information.
6. **Nginx Proxy Manager and Projects:** configure their own endpoints, credentials and policies where needed; they are not prerequisites for initial PCC installation.

Never commit credentials or runtime data. Use the credential store, preserve persistent data across updates, and keep identities and permissions scoped. Avoid repeating automatic bootstrap from multiple PCC instances against the same target until identity collision behavior has been verified.

## Documentation

- [Installation and recovery](docs/INSTALL.md)
- [Agent product guide](README_AGENTS.md)
- [Agent development guidelines](AGENTS.md)

Development changes are prepared on qa, validated through CI and isolated test environments, and promoted to main after validation. Production environments are not used for development testing.
