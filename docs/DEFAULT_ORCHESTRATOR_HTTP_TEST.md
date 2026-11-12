# Fast HTTP QA pipeline verification

FastAPI TestClient tests the real route handling and actual Git preparation with a local fixture repository substituted for the fixture HTTPS URL, a simulated Docker runner, and durable manual QA approval. Tests cover exact-SHA success, retained persistent data, approval authorization, duplicate approval rejection, mismatched SHA and disabled execution. This test never invokes Docker, remote hosts or production promotion. The Docker real integration remains workflow_dispatch-only.
