# Read-only recovery evidence composition

`inspect_recovery_evidence` combines the operation journal, write-once path
manifest and filesystem inventory for a pending disposable operation.

It reports missing manifests, unsafe filesystem evidence, missing destinations
and missing persistent directories. It **never** performs rollback, cleanup,
Docker operations or journal transitions.

The three inspections currently acquire the binding lock separately: the
result explicitly reports `consistent_snapshot: false` and
`evidence_complete: false`. Even a seemingly coherent result requires
manual runtime and content verification. A future iteration must provide a
single-lock consistent snapshot and stronger path identity validation.
