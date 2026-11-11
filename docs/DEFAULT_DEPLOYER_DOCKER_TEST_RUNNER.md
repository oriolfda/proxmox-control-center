# Opt-in Docker Compose test runner

DockerTestRunner implements stop/start/health using Docker Compose. It requires an existing sandbox root, a direct child target with compose.yaml, execute=True, and a pcc-test-* project. It is not wired to PCC API or CLI. CI mocks the Docker command boundary to test deployment, health and rollback, and does NOT start real containers. A dedicated disposable Docker host is required for real integration testing; the project name prefix is not a security boundary. Do not point this runner at a production daemon.
