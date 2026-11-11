# Default Deployer — experimental runtime modules

Two library-only building blocks have been added:

- `journal.py`: append-only fsynced transaction events, validated transitions, and explicit detection of interrupted/incomplete operations.
- `docker_runner.py`: a constrained Compose adapter with `stop` and `up -d --no-build --no-recreate`. It does not run `down`, `build`, `pull` or volume deletion.

**Important limitations**

- No CLI/API entry point invokes the Docker adapter or transaction prototype.
- Docker runner `health()` intentionally returns `False` until a trustworthy service-level health policy is designed.
- Journal and transaction are not integrated yet; journal alone does not provide crash recovery.
- The journal currently represents one transaction per binding; it cannot be reused for subsequent deployments without a redesigned transaction identifier/rotation scheme.
- No automatic rollback, credential provisioning, authenticated requests or remote target installation is available.

This is deliberately not ready for live deployment. Keep legacy O01, T01 and P01 unchanged.
