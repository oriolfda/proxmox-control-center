# Real Docker integration in GitHub Actions

A separate GitHub-hosted Ubuntu job uses an ephemeral Docker daemon and an Alpine fixture to test actual Compose startup, failed upgrade healthcheck, file rollback, persistent data preservation, and restored container health. The test is gated by PCC_RUN_REAL_DOCKER_TESTS=1 and uses a pcc-test-* project; cleanup runs in finally. No URIester CT or production Docker daemon is contacted. Docker integration test status must be checked in CI before claiming the end-to-end scenario passed.
