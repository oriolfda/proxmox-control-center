# ADR 0007: Treat Reference Repository As Immutable

Status: Accepted

## Context

There are three repository roles:

- production source, unavailable to OpenClaw;
- read-only reference repository;
- development repository for generic product work.

The reference repository is the behavioral baseline for URIester Control
Center.

## Decision

`../reference-control-center` is immutable and read-only. It may be consulted
for behavior, implementation and UI comparison. It must not be modified,
committed to or used as a development workspace.

All generic product work happens in `proxmox-control-center`.

## Consequences

- Behavioral comparisons can use the reference repo.
- Development changes are isolated to this repository.
- The baseline commit remains a stable anchor for regression analysis.
- Future documentation should cite baseline behavior from this repo and the
  reference comparison, not from production.

## Baseline Conflict

None. This formalizes the repository rule already stated in `AGENTS.md`.

## Open Follow-up

No open architectural issue.
