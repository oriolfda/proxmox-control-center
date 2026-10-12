# Auto Discovery

This document describes target auto-discovery behavior.

## Approved Decisions

- Auto-discovery should be used whenever possible.
- Proxmox discovers nodes, VMs, LXCs and resources.
- Docker hosts expose containers, images, ports, networks, health and Compose
  apps.
- TrueNAS is optional.
- The catalog is correlated with installed apps.
- The administrator is asked only when a real ambiguity exists.
- Discovery does not imply trust or write permission.

## Current Baseline

The baseline discovers:

- Proxmox resources through `/cluster/resources?type=vm`;
- Docker Compose apps on a fixed Docker host list;
- proxy hosts through NPM SQLite;
- Proxmox storage and disks for a fixed node;
- TrueNAS pools/disks through a fixed SSH target;
- Proxmox network interfaces through SSH to a fixed host.

The baseline correlates catalog entries with installed apps by matching app
names against discovered Compose project names.

## Target Discovery Responsibilities

### Proxmox Provider

Discover:

- nodes;
- VM/LXC resources;
- resource status;
- storage;
- available snapshot/backup mechanisms;
- host/network capabilities where available;
- candidate LXC hosts for Docker runtime discovery.

### Docker Provider

Discover from each configured or discovered Docker host:

- containers;
- images;
- ports;
- networks;
- health;
- Docker Compose project metadata;
- Compose config path where available;
- runtime services versus deploy-only services.

### TrueNAS Provider

When configured, discover:

- storage pools;
- disk health;
- optional catalog/storage metadata.

When not configured, the rest of the product continues with reduced storage or
catalog insight.

### NPM Provider

Initially preserve current behavior:

- read proxy host inventory;
- map domains to upstream targets;
- check domain and target health.

Future write support is out of scope unless separately approved.

### Catalog Correlation

The catalog is correlated against discovered runtime apps. Correlation may use:

- Compose project names;
- image names;
- labels;
- known catalog metadata;
- user confirmation when ambiguous.

The target is to ask the administrator only for real ambiguity, not for facts
that providers can discover.

## Trust Boundary

Discovery creates observations. It does not:

- mark a host managed;
- grant install permission;
- grant uninstall permission;
- authorize host-level changes;
- make a host a placement candidate by itself.

Policy must explicitly allow writes.

## Future Work

- Replace the fixed Docker host list with discovered/configured hosts.
- Record discovery provenance and confidence.
- Introduce ambiguous-correlation workflows.
- Distinguish discovered host capability from configured policy.
- Make optional providers absent-but-healthy from a product perspective.

## Open Questions

- How much Docker host discovery can be automatic from Proxmox alone.
- How imported existing Compose apps should be named when labels are missing.
- Whether catalog correlation should create user preferences or site
  configuration entries.
