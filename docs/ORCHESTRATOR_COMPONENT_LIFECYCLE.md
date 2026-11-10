# Orchestrator component lifecycle manifest — design phase

PCC remains one product repository and one GitHub/qa → Forgejo/qa → T01 → human validation → P01 pipeline.

The existing Project deployment manifest is unchanged. The new pure validator `app/orchestration/component_manifest.py` defines a separate component schema (v1) for an orchestrator release, with immutable SHA, version, supported lifecycle operations and mandatory human approval.

Operations:
- `install`: only for a new explicitly chosen host/CT.
- `adopt`: identify and register an existing instance without reinstalling; this is the intended path for O01.
- `upgrade`: requires a future authenticated preflight, backup, compatibility check, approval and health verification.
- `rollback`: return to a verified prior release without losing persistent state.

This is **declarative validation only**. No installer, execution API, secret resolver, UI action, or remote mutation has been added. The manifest is not permission to run commands. Existing O01/CT110/T01/P01 and managed projects are untouched.

Next: inspect real deployment manifests and O01 runtime, then implement read-only instance preflight and explicit approval boundaries before adding any lifecycle executor.
