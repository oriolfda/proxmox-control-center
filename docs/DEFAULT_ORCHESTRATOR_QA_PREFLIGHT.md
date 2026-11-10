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
docker compose -f compose.default-orchestrator.yml --profile default-orchestrator run --rm default-orchestrator python -m app.orchestration.runtime_config --config /app/data/orchestration/default-config.json --token-file /app/data/orchestration/default-token --check-config
```

The opt-in Compose service currently uses `network_mode: none` and a
loopback-only listener. PCC therefore **cannot connect to it yet**. This
isolated configuration is intentional for preflight, not production.
Do not register this runtime in Settings until a verified HTTPS ingress and
credential integration are available. Existing O01 remains unchanged.

Run unit tests with:

```sh
python -m unittest discover -s tests -p 'test_orchestration_runtime*.py'
```
