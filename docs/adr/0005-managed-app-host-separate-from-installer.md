# ADR 0005: Separate Managed App Host Preparation From App Installation

Status: Accepted

## Context

Installing an app and preparing a host to be safely managed are different
operations. The baseline assumes managed hosts are already prepared and calls
remote wrappers during app lifecycle operations.

The generic product must avoid silently changing Proxmox/LXC host
configuration as part of installing one app.

## Decision

Preparing a Managed App Host is an explicit administrative operation separate
from app installation.

Preflight must detect Docker, Compose, SSH, storage, wrappers, permissions and
required LXC features. The administrator must see proposed host-level changes
before they are applied.

The product documents three preparation modes:

- automatic;
- assisted;
- manual/AI.

## Consequences

- App install may create app-level resources only.
- App install placement may target only compatible hosts whose policy is
  `managed`.
- Host-level preparation requires explicit administrator action.
- Install routes must reject targets that are not prepared and authorized.
- Host preparation needs its own preflight, progress and validation flow.

## Baseline Conflict

The baseline has no general host preparation flow. It assumes wrappers and host
capabilities are present.

## Open Follow-up

The exact automatic/assisted implementation scope is future work.
