# ADR 0006: Smart Placement First With Policy-Bound Advanced Placement

Status: Accepted

## Context

The URIester baseline planner recommends a host using hard-coded CT roles and
category preferences. The generic product still needs a simple UX while
allowing administrators to choose another valid target when needed.

## Decision

Placement uses smart defaults first. The planner automatically proposes the
best compatible host whose policy is `managed`.

Advanced placement may allow selection of another compatible `managed` host,
but it must never bypass backend policy or app requirements. `limited` and
`readonly` hosts are never install placement candidates, including through
Advanced.

## Consequences

- Planner output must explain why a host is recommended, eligible or blocked.
- Advanced UI must consume backend eligibility, not recompute authority.
- Compatibility includes app requirements, host capabilities and policy. For
  install placement, policy must be `managed`.
- URIester-specific category preferences must become site policy/configuration
  rather than Core code.

## Baseline Conflict

The baseline hard-codes placement profiles in `app/install_planner.py`. This
must migrate to discovered capability plus site policy.

## Open Follow-up

The exact scoring formula for the generic planner remains future work.
