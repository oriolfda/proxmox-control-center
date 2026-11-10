"""Read-only credential adapter for native orchestrator discovery.

No secret is included in inventory, logs, or responses.
"""
from app.credential_store import (
    load_credential_secret, parse_secret_ref, CredentialStoreError,
)


class OrchestratorCredentialError(ValueError):
    pass


def resolve_orchestrator_token(ref, *, root=None):
    try:
        parsed = parse_secret_ref(ref)
        if parsed.provider != "orchestrator":
            raise OrchestratorCredentialError("Wrong credential provider")
        values = load_credential_secret(ref, root=root)
    except CredentialStoreError as exc:
        raise OrchestratorCredentialError("Orchestrator credential unavailable") from exc
    if set(values) != {"token"}:
        raise OrchestratorCredentialError("Invalid orchestrator credential fields")
    token = values["token"]
    if (not isinstance(token, str) or not 32 <= len(token) <= 4096
            or not token.isascii() or any(ch in token for ch in "\r\n")):
        raise OrchestratorCredentialError("Invalid orchestrator token")
    return token
