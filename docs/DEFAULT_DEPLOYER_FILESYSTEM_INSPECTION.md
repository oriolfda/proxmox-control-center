# Filesystem evidence for guided recovery

`inspect_recovery_filesystem(destination, stage, backup, persistence)`
inspects explicit paths read-only and returns existence, top-level names,
and presence of persistent directories. It rejects symlink components,
symlink entries, overlapping paths and unsafe input.

This is **evidence only**: it does not authenticate snapshots, validate
file contents, verify container health or correlate paths to an operation ID.
In particular the disposable transaction prototype currently uses random
stage/backup directory names and does not durably record them. Therefore
this API is not yet sufficient to reconstruct a crashed transaction.
No automatic actions or live deployment interfaces are enabled.
