# URIester Control Center Baseline

This document records the current URIester-specific baseline before any
functional refactor. It is based on the code in this repository and a
read-only comparison with `../reference-control-center`.

The development repo matches the reference Control Center baseline for
functional files. Excluding `.git`, the only current file present here and not
in the reference is `AGENTS.md`.

## Architecture And Components

The application is a small FastAPI backend plus a static single-page frontend.
It is deployed by `compose.yml` as two containers:

- `control-center`: main FastAPI process on port `8080`, serving `/api/*`,
  `/static/*`, and `static/index.html`.
- `renderer`: isolated FastAPI helper with `network_mode: none`, read-only
  filesystem and dropped capabilities, used to render TrueNAS app bundles into
  Docker Compose.

The main backend lives mostly in `app/main.py`. Supporting modules are grouped
by concern:

- Docker/SSH execution: `app/remote.py`.
- TrueNAS app catalog and install: `app/install_catalog.py`,
  `app/install_requirements.py`, `app/install_defaults.py`,
  `app/install_planner.py`, `app/install_executor.py`.
- Uninstall: `app/uninstall_executor.py`.
- Updates, protection, rollback and session persistence:
  `app/update_pipeline.py`, `app/update_policy.py`,
  `app/update_executor.py`, `app/update_protection.py`,
  `app/update_execution.py`, `app/update_rollback.py`,
  `app/update_sessions.py`.
- Local state stores: `app/app_secret_store.py`,
  `app/app_config_store.py`, `app/app_lifecycle_store.py`,
  `app/app_icon_store.py`, `app/install_sessions.py`.

The frontend is a single static app:

- `static/index.html`: header, nav, modal and logs drawer shell.
- `static/js/control-center.js`: all page rendering and API calls.
- `static/js/app-config.js`: URIester-specific app URL overrides.
- `static/css/control-center.css`: visual system for Apps, Containers, Discover,
  Proxy, Storage and Network views.

## Backend

The backend starts with `load_dotenv("/app/.env")` and requires Proxmox API
configuration in environment variables:

- `PVE_URL`
- `PVE_USER`
- `PVE_TOKEN_ID`
- `PVE_TOKEN_SECRET`

It uses Proxmox API token authentication and disables TLS verification in
`httpx.AsyncClient(verify=False)`.

The backend keeps in-memory state for:

- discovered Docker apps;
- per-host reachability;
- cached Proxmox resources;
- active install/uninstall/update prepare sessions;
- active network speed tests;
- proxy-health cache.

It has a background collector every five seconds. The collector refreshes all
hard-coded Docker hosts and the Proxmox VM/LXC resource list.

The principal API groups are:

- health: `/api/health`;
- Proxmox resources: `/api/containers`, `/api/resources/{type}/{vmid}`,
  `/api/resources/{type}/{vmid}/{action}`;
- apps: `/api/apps`, app detail, icon overrides, start/stop/restart/logs;
- catalog/discover: `/api/catalog/apps`, install plan, install resolve,
  install prepare, install session;
- uninstall sessions;
- update assessment, preflight, prepare, execute, progress;
- legacy/special Immich and Radarr update routes;
- protection snapshots/backups;
- proxy health and proxy host inventory;
- storage inventory;
- Proxmox network inventory, interface control and speed tests.

## Frontend

The UI is Catalan-first and branded as `URIester Control Center`. Navigation
contains:

- Overview;
- Containers;
- Apps;
- Xarxa;
- Proxy / Dominis;
- Discos;
- Projectes.

The JavaScript app renders all views directly into `#content`. It uses browser
fetch calls against the backend API and integrated modals/drawers rather than
native browser `alert`, `confirm` or `prompt`.

Important behavior to preserve:

- Apps view can show installed apps and Discover/catalog apps.
- App detail supports live status, logs, start, stop and restart.
- Install and uninstall operations use a lifecycle progress dialog plus a
  floating console with live command output.
- Install/uninstall/update session polling continues until terminal states.
- Containers/VMs can be powered through Proxmox API actions.
- Proxy, storage and network pages are operational, not static dashboards.

URIester-specific frontend assumptions include:

- page title and brand text are hard-coded as URIester;
- many labels mention URIester directly;
- `static/js/app-config.js` maps fixed `CT:app` keys to fixed internal URLs;
- network UI treats `nic2` as protected management interface and `wlp12s0` as
  the Wi-Fi reconnect target.

## Renderer

`renderer/app.py` is a dedicated TrueNAS app renderer. It accepts a bundle of
files and values over `/render`, writes the bundle to a temporary directory,
loads the app's embedded `templates/library/base_v*` as `ix_lib`, renders
`templates/docker-compose.yaml` with Jinja2 and validates that the result is a
Compose object with services.

The renderer is intentionally isolated in `compose.yml`:

- no network;
- read-only filesystem;
- `/tmp` tmpfs;
- no Linux capabilities;
- `no-new-privileges`;
- small PID and memory limits.

URIester assumptions still present:

- service and temp prefixes use `uriester-renderer` / `uriester-render-*`;
- errors refer to a TrueNAS renderer rather than a generic catalog renderer.

## Apps And Containers

Docker apps are discovered from four fixed Docker hosts:

- CT `110`, name `infra`, IP `192.168.0.215`;
- CT `111`, name `webapps`, IP `192.168.0.216`;
- CT `112`, name `media`, IP `192.168.0.217`;
- CT `113`, name `immich`, IP `192.168.0.218`.

Discovery uses Docker metadata. Local discovery can use `/var/run/docker.sock`;
remote discovery uses SSH as `controlcenter@{host.ip}` with
`/root/.ssh/controlcenter_ed25519`. Containers are grouped by Docker Compose
project labels. One-off services and services that only satisfy
`service_completed_successfully` dependencies are excluded from final runtime
apps.

Each app record includes host, CT, compose working directory, compose file,
components, health, CPU and memory. Component logs are read with `docker logs`
and bounded by the requested tail size.

Lifecycle actions:

- restart: `cd {compose_dir} && docker compose restart`;
- start/stop: `docker start|stop` all containers with the Compose project
  label;
- logs: `docker logs --tail ... --timestamps`.

## Discover And Catalog

Catalog data comes from the upstream TrueNAS Apps repository:

- catalog index: `https://raw.githubusercontent.com/truenas/apps/master/catalog.json`;
- install artifacts: raw GitHub files under `trains/{train}/{app}/{version}`;
- install bundle: GitHub contents API for the same app/version tree.

The catalog layer normalizes TrueNAS catalog entries and augments them with
metadata such as categories, images and deployment telemetry from
`https://telemetry.sys.truenas.net/apps/truenas-apps-stats.json`.

Installed detection is name-based: it compares discovered Docker Compose
project names against each catalog entry's `catalog_name`, `name` and `title`.
Preserved state is inferred from local lifecycle state and stored secrets.

## Installation And Planner

The planner is currently URIester-specific. `app/install_planner.py` defines
host placement by fixed CT ID:

- CT `110` role `infra`, capabilities `docker`, `nesting`, `tun`,
  `docker_net_admin`, `docker_net_raw`, preferred for networking, monitoring,
  security, authentication and management.
- CT `111` role `webapps`, managed storage root `/apps/uriester-managed`,
  capabilities `docker`, `nesting`, preferred for general web/productivity apps.
- CT `112` role `media`, managed storage root `/mnt/nvme2-apps`, capabilities
  `docker`, `nesting`, preferred for media.
- CT `113` role `immich`, protected, not a placement target.

Compatibility is derived from TrueNAS app requirements:

- Docker capability `NET_ADMIN` requires platform capability
  `docker_net_admin`.
- Docker capability `NET_RAW` requires `docker_net_raw`.
- Docker capability `SYS_MODULE` and host mount `/lib/modules` require
  `kernel_modules`.
- TrueNAS `ix_volume` storage fields require `managed_storage`.

The planner scores hosts using catalog categories and preferred categories,
then recommends the highest-scoring compatible unprotected host.

The install executor preserves these semantics:

- validate catalog bundle and render Compose before mutation;
- call the privileged wrapper to prepare the host/app;
- generate or reuse secrets;
- create only managed storage paths under the target app root;
- stream commands and stdout/stderr to the UI console;
- redact private values in console output;
- install rendered Compose through the wrapper;
- pull and start services through the Compose wrapper;
- validate Compose configuration and runtime services;
- persist reusable config/secrets;
- refresh inventory after completion;
- on failure or cancellation, run rollback.

Privileged installation commands are expected on the target host:

- `/usr/local/sbin/controlcenter-install state`;
- `prepare`;
- `generate-rsa-jwk`;
- `mkdir-storage`;
- `install-compose`;
- `validate-service`;
- `diagnose`;
- `down`;
- `delete-storage`;
- `cleanup-project`;
- `is-managed`.

Compose operations are expected through:

- `/usr/local/sbin/controlcenter-compose`;
- `/usr/local/sbin/controlcenter-compose-file`.

## Lifecycle

The preserved lifecycle is:

`Discover -> Install -> Apps -> Start/Stop/Restart/Logs -> Update -> Uninstall`

Install phases:

- prepare;
- secrets;
- storage;
- render;
- deploy;
- validate;
- register;
- refresh.

Uninstall phases:

- verify;
- stop;
- storage;
- cleanup;
- refresh.

Update phases:

- verify;
- protect;
- update;
- validate;
- refresh.

Long operations are represented as sessions with progress rows, console lines,
status, current phase, timestamps and errors. Some sessions are in memory while
also persisted under `/app/data`.

## Updates

There are three update paths in the current baseline:

1. Generic catalog update path.
2. Docker Compose/Radarr legacy path.
3. Immich legacy path.

The generic path uses catalog assessment, an update policy, preflight checks,
protection, a persisted manifest, journaled execution and progress retrieval.
The default policy validates Compose config and installed version, backs up the
Compose file, rewrites image tags, pulls images, brings services up, validates
running containers and target image versions, then refreshes inventory.

Update execution relies on the same remote wrapper model:

- `controlcenter-compose config-quiet`;
- `controlcenter-compose config-images`;
- `controlcenter-compose ps-q`;
- `controlcenter-compose pull`;
- `controlcenter-compose up`;
- `controlcenter-compose-file replace-image`.

`app/update_profiles.json` currently contains a profile for `prowlarr` with an
HTTP API backup capability. That capability reads an API key from a mounted XML
config file, triggers an application backup through localhost HTTP, verifies the
resulting ZIP artifact and records artifact metadata.

## Uninstall

Uninstall is allowed only for apps verified by the privileged wrapper as
managed by URIester. The backend calls:

- `controlcenter-install is-managed`;
- `controlcenter-install down`;
- optionally `controlcenter-install delete-storage`;
- `controlcenter-install cleanup-project`.

If persistent storage is not deleted, local lifecycle state is marked
`preserved`. If persistent storage is deleted, the app's local secrets, config
and lifecycle records are removed.

Cancellation is allowed during verification and before destructive phases.
After services are being stopped and cleanup begins, cancellation is restricted
to avoid ambiguous partial state.

## Consoles, Sessions, Cancellation And Rollback

Command execution streams through `app/remote.py`. Remote commands use SSH with:

- identity file `/root/.ssh/controlcenter_ed25519`;
- `BatchMode=yes`;
- `ConnectTimeout=3`;
- `StrictHostKeyChecking=yes`;
- `UpdateHostKeys=no`.

The streaming wrapper captures stdout/stderr together and supports cooperative
cancellation by terminating the child process when a cancel flag is observed.

Install rollback preserves preexisting state:

- records whether project, storage, secrets and config existed before install;
- on failure/cancellation, runs `down`, conditionally deletes created storage,
  runs `cleanup-project`, and restores or removes local secrets/config;
- attempts to collect `controlcenter-install diagnose` output;
- redacts known private strings from console and diagnostics.

Update preparation persists sessions, protection manifests, rollback state,
rollback dry-run state and update execution state under
`/app/data/update-sessions/{session_id}`. Manifests require verified protection
actions and verified original image identities before execution.

## Secrets, Config, Lifecycle And Icon Stores

Runtime state is stored under `/app/data`:

- `/app/data/app-secrets/CT{vmid}/{app}.json`;
- `/app/data/app-config/CT{vmid}/{app}.json`;
- `/app/data/app-lifecycle/CT{vmid}/{app}.json`;
- `/app/data/app-icons/CT{vmid}/{app}.json`;
- `/app/data/install-sessions/{session_id}/session.json`;
- `/app/data/install-sessions/{session_id}/diagnostic.json`;
- `/app/data/update-sessions/{session_id}/...`;
- `/app/data/network-speedtests.json`.

Stores enforce conservative filename validation and write atomically. Secret,
config, lifecycle and icon store directories are chmod `0700`; stored files are
chmod `0600`. Icon overrides are restricted to `/static/icons/...` paths.

Secrets are generated or reused locally in the backend store. Private values
are inserted into render values but redacted from console output. RSA/JWK pairs
are generated remotely by the privileged install wrapper.

## Networking, Storage And Proxy

Networking is tied to the Proxmox host at `192.168.0.200`, accessed as
`root@192.168.0.200` over SSH. Discovery runs a Python script on the host that
reads `/sys/class/net`, `ethtool`, `lspci`, `ip -j addr`, `ip -j route`,
bridge memberships and `iw dev ... link`.

Network controls:

- bring interface up/down using `ip link set dev ...`;
- block down action for `nic2` because it is the PVE management interface;
- reconnect Wi-Fi only for `wlp12s0` with `wpa_cli -i wlp12s0 reconnect`;
- run Ookla `speedtest` over SSH with a pseudo-terminal and parse live output.

Storage combines:

- Proxmox API storage, ZFS pools, disk list and NVMe SMART data for node
  `proxmox`;
- TrueNAS pool and disk inventory via SSH to `truenas_admin@192.168.0.210`
  using `midclt call`.

Proxy inventory and health are tied to Nginx Proxy Manager:

- SQLite database path `/npm/database.sqlite`;
- Docker bind mount from `/opt/infra/npm/data/database.sqlite`;
- proxy health checks read enabled `proxy_host` rows;
- public domains are checked over HTTPS with curl using
  `--resolve {domain}:443:192.168.0.215`;
- upstream targets are checked by TCP connect to `forward_host:forward_port`.

## Remote Access, SSH, Wrappers And Privileged Execution

The baseline assumes two classes of SSH access:

- `controlcenter@{Docker host IP}` for managed app/container hosts.
- `root@192.168.0.200` for Proxmox host network operations.
- `truenas_admin@192.168.0.210` for TrueNAS storage inventory.

The main container must have:

- `/root/.ssh/controlcenter_ed25519`;
- `/root/.ssh/known_hosts`;
- access to `/var/run/docker.sock`;
- read-only access to NPM SQLite at `/npm/database.sqlite`.

Privileged operations are intentionally delegated to sudo-wrapped commands on
managed hosts. The backend assumes passwordless `sudo -n` for specific
wrappers and does not implement host preparation or wrapper installation.

## Integrations

### Proxmox

Proxmox is integrated through both API and SSH:

- API for VM/LXC inventory, power actions, snapshots, vzdump backups, storage,
  ZFS pools, disks and SMART data.
- SSH for host network inventory, interface changes and speed tests.

The Proxmox node name is hard-coded as `proxmox` in storage, backup recovery
and network responses.

### Docker

Docker is the runtime model for Apps. Discovery uses `docker ps`, `docker
stats` and `docker inspect`. Lifecycle uses Docker Compose metadata and
wrappers for privileged Compose operations.

### TrueNAS

TrueNAS appears in two roles:

- source catalog and renderer compatibility for TrueNAS Apps;
- physical storage inventory over SSH to the TrueNAS host.

The product currently treats the TrueNAS Apps catalog as the Discover source
and converts TrueNAS app bundles into Docker Compose for LXC hosts.

### Nginx Proxy Manager

NPM integration is read-only through the SQLite database. It exposes configured
domains and backend targets, plus health checks.

## URIester-Specific Paths, IDs, IPs And Names

Current fixed identifiers:

- Control Center brand: `URIester Control Center`.
- Main service/container: `uriester-control-center`.
- Renderer service/container: `uriester-renderer`.
- Proxmox node: `proxmox`.
- Proxmox SSH host: `root@192.168.0.200`.
- TrueNAS SSH host: `truenas_admin@192.168.0.210`.
- NPM/proxy IP used by curl resolve: `192.168.0.215`.
- Docker hosts:
  - CT110 `infra` at `192.168.0.215`;
  - CT111 `webapps` at `192.168.0.216`;
  - CT112 `media` at `192.168.0.217`;
  - CT113 `immich` at `192.168.0.218`.
- Managed storage roots:
  - CT111: `/apps/uriester-managed`;
  - CT112: `/mnt/nvme2-apps`.
- NPM database source path:
  `/opt/infra/npm/data/database.sqlite`.
- Mounted NPM database path:
  `/npm/database.sqlite`.
- SSH key path:
  `/root/.ssh/controlcenter_ed25519`.
- Known hosts path:
  `/root/.ssh/known_hosts`.
- Install/update backup root:
  `/home/controlcenter/update-backups`.
- Generated app Compose path:
  `/opt/{app}/compose.yml`.
- Proxmox backup storage:
  `local`.
- Protected management NIC:
  `nic2`.
- Wi-Fi reconnect interface:
  `wlp12s0`.

Special app assumptions:

- CT113 is a protected Immich host.
- Immich update legacy flow only accepts CT113 and target `v3.2.2`.
- A recovered Immich ready-session contains a specific dump filename, dump
  size and vzdump volume name from the 2026-09-20 operation.
- Radarr legacy update flow only accepts app key `112:radarr` or
  `ct112:radarr`, CT112, and compose file
  `/opt/media/radarr/docker-compose.yml`.
- Docker Compose update provider currently supports `radarr` by mapping image
  substring `/radarr:` to GitHub repository `Radarr/Radarr`.
- `prowlarr` has a custom HTTP API backup profile.

## Behavior To Preserve

- Background refresh of Docker app inventory and Proxmox resources.
- Compose-project grouping and exclusion of deploy-only/one-off containers from
  final runtime apps.
- Live app status, logs and lifecycle actions.
- Proxmox resource power actions with live cache synchronization.
- TrueNAS Apps catalog browsing, installed matching and preserved-state
  detection.
- Install planning with compatible/protected target handling.
- Render-before-mutate install flow.
- Managed storage path validation under the selected app root.
- Automatic secret generation, reuse/reset policy and console redaction.
- Install sessions with progress, command console, cancellation and rollback.
- Uninstall sessions with safe cancellation boundaries and preserved data mode.
- Update assessment, preflight, protection, manifest verification, execution
  and progress.
- Rollback manifest/state model for updates.
- Proxy/NPM read-only inventory and health checks.
- Storage view combining Proxmox and TrueNAS inventory.
- Network inventory, interface actions and live speed tests.
- Renderer isolation properties.

## URIester-Specific Assumptions To Externalize

- Product branding and UI text that names URIester.
- Fixed Docker host list, CT IDs, names, IPs and roles.
- Fixed host placement policy and preferred categories.
- Managed storage roots.
- Protected host policy for CT113/Immich.
- Proxmox URL, node name, SSH host and SSH user.
- TrueNAS SSH host/user and use of `midclt`.
- NPM SQLite mount path and source path.
- Proxy IP used for `curl --resolve`.
- SSH key and known_hosts paths.
- Wrapper command paths and host preparation requirements.
- Management NIC and Wi-Fi interface names.
- App URL overrides in `static/js/app-config.js`.
- Legacy special update flows for Immich and Radarr.
- Recovered Immich operation constants.
- Backup storage name `local`.
- User-Agent strings containing URIester.
- Runtime data roots under `/app/data` if the product needs configurable data
  directories.

## Runtime/State That Must Never Become Source Configuration

- `.env` values and Proxmox API token secrets.
- `/app/data/app-secrets/**`.
- `/app/data/app-config/**`.
- `/app/data/app-lifecycle/**`.
- `/app/data/app-icons/**`.
- `/app/data/install-sessions/**`.
- `/app/data/update-sessions/**`.
- `/app/data/network-speedtests.json`.
- Generated diagnostics and console logs.
- Protection manifests, rollback states, dry-run states and update execution
  journals.
- Generated Docker Compose files on app hosts.
- Generated application storage under managed storage roots.
- Generated app credentials and RSA/JWK pairs.
- NPM SQLite database contents.
- Docker runtime inventory, image IDs, container IDs, health and stats.
- Proxmox task IDs, snapshot names and vzdump volumes.
- TrueNAS disk serials, pool topology and live health metrics.
- Speedtest result URLs and historical speed test records.
- Any SSH known-host material or private keys.

## Unknowns Requiring Later Investigation

- Exact contract and installation procedure for the remote wrappers
  `controlcenter-install`, `controlcenter-compose` and
  `controlcenter-compose-file`.
- Whether host access policies are enforced anywhere outside the hard-coded
  protected CT113 planner rule.
- How a new Managed App Host should be prepared without silently changing LXC
  host configuration.
- Whether generic install should support advanced placement or only recommended
  placement.
- Full rollback behavior in `app/update_rollback.py` needs separate review
  before refactoring.
- Which existing URIester apps depend on hard-coded URL overrides versus
  discoverable ports/proxy metadata.
- Whether `/opt/{app}/compose.yml` is a wrapper convention or a true required
  product contract.
- Whether `/apps/uriester-managed` and `/mnt/nvme2-apps` map to different
  storage durability/performance policies.
- Whether the Proxmox host should be accessed only by API or also by SSH in the
  generic product.
- Whether TrueNAS storage inventory belongs in the core product or a TrueNAS
  provider.
- Whether NPM should remain read-only or grow write operations later.
- Which update profiles beyond `prowlarr`, `radarr` and `immich` are expected.
- Whether the TrueNAS Apps catalog is the long-term generic catalog source or
  only the URIester seed catalog.
- How credentials should be referenced by site configuration without exposing
  values to the browser.
