# Default Orchestrator: isolated QA preflight

The native Default is not the Legacy/O01 engine. It does not yet implement
deploy, approve, webhooks, or SSH execution. This milestone is read-only.

Create `data/orchestration/default-config.json` on a **test host**:

```json
{"schema_version":1,"orchestrator_id":"default","targets":[],"projects":[]}
```

Create `data/orchestration/default-token` with at least 32 random ASCII
characters, mode `0600`. Do not commit the token or real configuration.

Validate the mounted configuration **without starting the service**:

```sh
docker compose -f compose.yml -f compose.default-orchestrator.yml --profile default-orchestrator run --rm --no-deps default-orchestrator python -m app.orchestration.runtime_config --config /app/data/orchestration/default-config.json --token-file /app/data/orchestration/default-token --check-config
```

The opt-in Compose service now listens with HTTPS on the **internal Compose\nnetwork only**. It publishes no host port. When started using both\n`compose.yml` and `compose.default-orchestrator.yml`, PCC and the Default\nservice share that network. A TLS certificate and private key must be\nprovisioned at `data/orchestration/tls/server.crt` and `server.key`; the\ncertificate must cover DNS name `default-orchestrator` and PCC must trust\nits issuing CA. The certificate and token must never be committed.\n\nThe service is still **opt-in** and is not automatically started by PCC.\nPCC discovery supports a dedicated trust bundle via environment variable\n`PCC_ORCHESTRATOR_CA_FILE=/app/data/orchestration/tls/ca.crt`.\nThe CA file must be provisioned outside Git in the mounted PCC data volume,\nand the server certificate must have the DNS SAN `default-orchestrator`.\nThe HTTPS client continues to require certificate and hostname verification.\n\nDo not register it in Settings until certificate trust, credential\nresolution, and a live read-only connectivity check have been validated. Existing O01 remains unchanged.

Run unit tests with:

```sh
python -m unittest discover -s tests -p 'test_orchestration_runtime*.py'
```
