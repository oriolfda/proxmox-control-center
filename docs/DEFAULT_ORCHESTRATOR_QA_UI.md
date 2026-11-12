# PCC Default QA panel

Projects now includes a separate optional Default Orchestrator QA panel. It reads configured bindings, displays the latest deployment status and exact SHA, and offers manual QA approval with an explicitly supplied token. It does not modify existing O01 actions or promote to production. The approval API remains disabled by default. This is an initial interface pending role-based authorization and UI integration tests.
