# Operation log hardening

The read-only recovery inspector now opens operation journals with
`O_NOFOLLOW` and validates the opened file descriptor (owner, regular file,
private permissions, and a single hard link). It rejects partial final JSONL
records, blank lines and malformed data instead of silently skipping them.

These checks are **fail-closed**, not automatic repair. Manual inspection is
required for corrupted or interrupted journals. No live deployer, CT, Docker
runtime or automatic rollback is enabled by this change.
