# Recovery snapshot under one binding lock

`inspect_locked_recovery` reads the journal, operation path manifest, and directory inventory while holding the same binding lock. This prevents cooperating deployer transactions from interleaving these reads. It does not prevent external processes from modifying paths, verify runtime health, or authorize rollback. The older non-atomic evidence helper remains for compatibility. Next milestone: an isolated real runner and end-to-end deploy/rollback tests rather than further micro-hardening.
