# Proxmox Control Center installation

[English](INSTALL.md) · [Català](INSTALL.ca.md) · [Español](INSTALL.es.md) · [Galego](INSTALL.gl.md) · [Euskara](INSTALL.eu.md)

This guide installs Proxmox Control Center itself. It does not install apps from
Discover and it does not prepare Docker app hosts.

## Initial installation from Proxmox VE

On the target Proxmox node, as root, download and inspect the entry point:

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/main/install.sh -o install.sh
bash install.sh
```

The interactive installer lists local running CTs or creates a new unprivileged
Debian 12/13 CT using active storage and bridge. If no compatible downloaded
template exists, it offers an official Proxmox template download. Choose DHCP
or static IPv4/CIDR and gateway. Docker Engine and Compose v2 are installed from
Docker's signed Debian repository for new CTs. An existing running Debian CT
without Docker can be prepared after explicit confirmation, provided its LXC
features are already compatible. Existing working Docker installations are reused;
partial or unhealthy Docker installations are rejected, and existing LXC
configuration is never changed.
The installer resolves main to an immutable commit before downloading PCC.
The target path is /opt/proxmox-control-center. Only an incomplete installation with
an installer-owned state marker can be resumed, using its pinned commit and port.
Unknown directories and completed installs are refused. No CT is destroyed.
If Docker preparation fails before the marker exists, inspect/repair Docker first.
Use the URL printed after the health check to complete native PCC onboarding.
This version supports the local node only. QA testing needs no clone:

```bash
curl -fsSL https://raw.githubusercontent.com/oriolfda/proxmox-control-center/qa/install.sh -o /tmp/pcc-install-qa.sh && bash /tmp/pcc-install-qa.sh --ref qa
```

Choose a new disposable CT with a free ID and hostname pcc-install-test.
Verify the printed URL, /api/health and initial onboarding. Run the same command
again, select that CT, and verify completed installs are refused. To test resume,
interrupt a disposable installation during the Compose build, then select that
CT again. Verify the pinned commit, existing data and port are retained.
Never use production or an existing service CT for interruption tests.

## Prerequisites

- Linux host.
- Docker Engine installed and usable by the current user.
- Docker Compose v2 (`docker compose ...`).
- At least 2 GiB of free disk space for the initial build and runtime.
- One available TCP port for the web UI.
- Supported CPU architecture: `amd64`/`x86_64` or `arm64`/`aarch64`.

The local Docker-host installer does not install Docker automatically and does not ask for Proxmox,
TrueNAS, Nginx Proxy Manager, Docker host, CT ID, storage, SSH key or API token
values. Those belong to the web onboarding and later provider setup flows.

## Install

From a fresh clone:

```bash
./install.sh
```

The installer runs preflight checks, creates local persistent directories,
builds the two Docker images, starts the services with Docker Compose and waits
until `/api/health` responds.

The renderer sidecar keeps its locked-down runtime: read-only filesystem,
`network_mode: none`, `cap_drop: ALL`, `no-new-privileges`, memory and PID
limits, and only the shared Unix socket directory mounted from `data/renderer-run`.

By default it uses port `8080` if available. To choose a port explicitly:

```bash
./install.sh --port 8090
```

Docker Compose identity is also installation-local. The default project name is
`proxmox-control-center`. To run another isolated PCC instance on the same
Docker host, use a different install directory, a different port and a different
instance name:

```bash
./install.sh --port 8082 --instance-name proxmox-control-center-fresh
```

Instance names must use lowercase letters, digits, hyphens or underscores, and
start with a lowercase letter or digit. Re-running the installer in an existing
installation reuses the persisted `COMPOSE_PROJECT_NAME`.

For automation without prompts:

```bash
./install.sh --non-interactive
```

To run only preflight checks:

```bash
./install.sh --preflight-only
```

After a successful install, open the printed URL:

```text
http://<host>:<port>/
```

The next step is the initial Proxmox onboarding in the browser.

## Port Persistence

The selected port and instance identity are written to `.env`. Docker Compose
reads that file automatically:

```text
PCC_PORT=8080
COMPOSE_PROJECT_NAME=proxmox-control-center
```

Re-running the installer preserves an existing `.env`.

## Persistent Data

Runtime data is stored under `./data`, separate from the source code:

- `data/site/` for Site Configuration.
- `data/secrets/` for provider credential store metadata/secrets.
- `data/app-secrets/`, `data/app-config/`, `data/app-lifecycle/`,
  `data/app-icons/` for application metadata managed by PCC.
- `data/install-sessions/` and `data/update-sessions/`.
- `data/network-speedtests.json` when network tests are used.
- `data/renderer-run/` for the renderer Unix socket runtime directory.

`docker compose down` and `docker compose up` do not remove this data. Code
updates should not delete `./data`.

## Start And Stop

Stop containers while preserving data:

```bash
docker compose down
```

Start again:

```bash
docker compose up -d
```

Rebuild after updating code:

```bash
docker compose build
docker compose up -d
```

Check health:

```bash
curl -fsS http://localhost:${PCC_PORT:-8080}/api/health
```

## Uninstall

Remove containers but preserve data:

```bash
docker compose down
```

Remove containers and local images while preserving data:

```bash
docker compose down --rmi local
```

Completely remove the installation data only when you are certain you no longer
need the SiteConfig or credential store:

```bash
docker compose down
rm -rf data .env
```

That last command is destructive.

## Troubleshooting

- If Docker is not usable, add the current user to the Docker group or run from
  an account that can use Docker.
- If the selected port is occupied, re-run with `--port <free-port>`.
- If health does not become OK, inspect logs:

```bash
docker compose logs --tail=200 control-center
docker compose logs --tail=200 renderer
```

- If onboarding cannot connect to Proxmox, fix that in the browser setup flow;
  do not place Proxmox secrets in `.env` or Compose.

## Planned optional Default Orchestrator installation (not implemented yet)

The current installer **does not** provision or start the native Default Orchestrator.
Future initial setup must offer PCC and an independently selectable, opt-in native
Default component. The target Linux/Docker host or CT must be selectable without
assuming the installer itself runs in that CT. Remote deployment needs an
explicitly authorized transport and preflight; it must not modify Proxmox hosts
or protected infrastructure implicitly.

The installer must provision persistent configuration, a random token, a
hostname-valid TLS certificate and CA trust, the PCC credential-store reference
and native registry entry, then run the read-only connectivity check before
reporting success. Secrets and private keys must never be committed or printed.
Re-runs must preserve existing configuration and credentials, and fail safely on
incompatible existing instances. Users must be able to add the optional service
later without reinstalling PCC. No legacy O01 or production deployment changes
are part of this feature.

Until this feature is implemented and tested, use the isolated QA preflight in
`docs/DEFAULT_ORCHESTRATOR_QA_PREFLIGHT.md`; do not assume the installer has
already configured the native service.
