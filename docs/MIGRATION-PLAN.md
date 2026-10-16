# Migration Plan

This plan describes an incremental path from the URIester baseline to the
generic Proxmox Control Center architecture. It is not a final task schedule;
it is the sequencing constraint for future implementation.

## Approved Decisions

- Refactor incrementally, not as a rewrite.
- Every phase must leave the system coherent and testable.
- Preserve behavior documented in `URIester-BASELINE.md` unless an approved ADR
  changes it.
- Extract abstractions/configuration first; remove hard-codes after replacement
  behavior exists.
- Do not use production infrastructure as an autonomous lab.
- Use `../reference-control-center` read-only for behavioral comparison.

## Current Baseline

The baseline is functional but site-specific. Hard-codes are concentrated in:

- `app/main.py`;
- `app/install_planner.py`;
- `static/js/app-config.js`;
- `compose.yml`;
- network, storage and proxy functions;
- special Immich/Radarr update flows.

## Phase 0: Documentation And Decision Records

Status: started by this document set.

Goals:

- baseline inventory;
- target architecture;
- host management model;
- security model;
- ADRs for approved decisions.

Exit criteria:

- docs distinguish approved decisions, baseline, future work and open
  questions;
- no functional code changed.

## Phase 1: Site Configuration Skeleton

Status: implemented in `refactor/site-config-foundation`.

Goals:

- introduce a site configuration loading boundary;
- represent current URIester constants as configuration defaults or migrated
  site config;
- reference credentials without storing secret values in source;
- keep behavior identical.

Implemented:

- added a generic `SiteConfig`/`SiteHost`/`HostPolicy` model with hosts as a
  collection rather than CT-specific fields;
- added a URIester bootstrap configuration for the current Docker hosts,
  roles, IPs, storage roots, capabilities and host policies;
- moved the Docker host inventory, Docker SSH key path and install planner host
  profiles to consume the site configuration boundary where this is covered by
  tests;
- represented CT113/Immich as a readonly configured host instead of adding a
  new conceptual exception;
- kept provider-specific Proxmox, TrueNAS, NPM, networking, frontend override
  and legacy Immich/Radarr behavior as explicit future migration work.

Validation:

- current URIester hosts still load;
- app discovery matches baseline;
- no source file contains new URIester infrastructure constants outside
  compatibility/default config.

## Phase 2: Provider Boundaries

Goals:

- separate Proxmox, Docker, TrueNAS and NPM integration code behind provider
  modules;
- keep current API behavior stable;
- preserve optional-provider degraded behavior.

Validation:

- compare Apps, Containers, Proxy, Storage and Network behavior against
  baseline/reference;
- provider absence returns clear degraded states where applicable.

## Phase 3: Capability And Policy Enforcement

Status: implemented for Docker application placement and lifecycle operations.

Goals:

- persist host policies;
- distinguish capability from policy;
- enforce managed/limited/readonly in backend;
- expose policy decisions to UI.

Required tests from `AGENTS.md`:

- managed permitted operations work;
- limited permitted lifecycle operations work;
- limited forbidden writes are rejected;
- readonly writes are rejected;
- readonly reads continue;
- readonly hosts never become install placement candidates;
- limited hosts never become install placement candidates;
- Advanced placement cannot bypass limited or readonly policy;
- policies survive restart;
- frontend reflects backend authorization but is not the security layer.

Implemented:

- host policy and explicit limited-host operations persist in SiteConfig;
- one backend authorization decision covers inventory, status, logs,
  start/stop/restart, install, update, uninstall and host preparation;
- readonly hosts retain read access but reject every host write;
- limited hosts retain read access and only permit explicitly allowlisted
  start/stop/restart operations;
- install placement and host preparation remain exclusive to validated managed
  hosts;
- application payloads expose operation decisions and reasons so the frontend
  can disable blocked controls without becoming the security boundary;
- update, uninstall and lifecycle endpoints revalidate policy immediately
  before creating or executing work.

## Phase 4: Managed App Host Preparation

Goals:

- implement preflight for Docker, Compose, SSH, wrappers, permissions, storage
  and required LXC features;
- document and expose automatic, assisted and manual/AI preparation modes;
- ensure app install does not perform silent host preparation.

Validation:

- app install refuses unmanaged/unprepared targets;
- preflight explains missing prerequisites;
- host-level changes require explicit administrative action.

## Phase 5: Placement Planner Generalization

Goals:

- planner consumes app requirements, discovered capabilities and policy;
- smart default proposes best managed compatible host;
- Advanced shows only eligible compatible managed hosts;
- limited/readonly are excluded from install placement.

Validation:

- current URIester placement behavior is reproduced through config/policy;
- protected Immich behavior is represented as policy rather than CT hard-code.

## Phase 6: Security And Credential Store

Goals:

- introduce backend credential references;
- validate provider credentials through providers;
- prevent secret values from browser responses;
- move SSH key/path assumptions behind site/provider config.

Validation:

- Proxmox token auth continues to work;
- secrets are redacted in consoles;
- tests assert secret values are not returned.

## Phase 7: i18n Extraction

Goals:

- add message catalog and language preference;
- extract generic UI strings progressively;
- avoid bundling behavior refactors with string moves.

Validation:

- migrated views render with fallback language;
- untranslated provider values remain stable.

## Phase 8: Hard-Code Removal And Cleanup

Goals:

- remove URIester branding from generic Core;
- remove CT/IP/node/path/interface constants from Core;
- retire or quarantine legacy special-case flows after generic replacements
  preserve behavior.

Validation:

- URIester behavior can be reproduced through site config;
- generic install works in a non-URIester lab;
- reference comparison confirms no unintended regressions.

## Open Questions

- Which phase should introduce persistent site config storage versus an interim
  config file.
- Whether the first lab target exists and how it will be provisioned.
- Whether legacy Immich/Radarr flows remain compatibility modules or are
  replaced by generic update profiles.
