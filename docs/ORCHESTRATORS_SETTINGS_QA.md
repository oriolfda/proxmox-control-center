# PCC QA — Settings / Infraestructura / Orquestradors

Implemented on GitHub branch `qa` only; not deployed.

## Existing PCC integration

- `app/orchestrator_inventory.py` reads a local versioned JSON registry at `/app/data/orchestrators/registry.json` (override `PCC_ORCHESTRATOR_REGISTRY_FILE`). The file is not created automatically.
- `GET /api/orchestrators` in `app/main.py` returns a **redacted**, read-only inventory. It does not resolve secrets or call O01.
- `static/js/control-center.js` reuses the existing `renderSettings()` navigation and `settings-list` styling to display the Orquestradors tab. Every dynamic value is escaped using the existing `esc()`.
- Missing registry -> `not_configured`, malformed registry -> `invalid_configuration`; both fail closed with an empty list.
- No execution, approval, polling, deployment, credential mutation or configuration editing.

## Current limitations

- This is an **inventory**, not a verified discovery connection; enabled entries are shown as `not_checked`, not `connected`.
- The GET endpoint uses the existing PCC API's current access model; review authentication and authorization before exposing any sensitive or operational functionality.
- The registry file is intentionally absent by default; O01 has **not** been registered or reinstalled.
- The standalone `pcc-orchestrator` protocol client is not imported into PCC yet. The next phase must align both schemas, review TLS trust and validate live O01 compatibility before enabling connections.
- GitHub commit does not mean QA CI has passed; check workflow separately.

## Boundary

No changes to CT110, O01, T01, P01, BOTC, Emma Wedding or QA-Suite. No merge to `main`, no deployment.
