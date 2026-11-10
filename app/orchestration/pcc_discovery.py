"""Opt-in authenticated discovery through PCC's existing credential store.

No network I/O on import, no registry mutation, no execution routes.
"""
from app.orchestration.credentials import resolve_orchestrator_token
from app.orchestration.discovery import inspect_registered
from app.orchestration.registry import RegisteredOrchestrator


def inspect_with_pcc_credentials(entry, *, credential_root=None, connection_factory=None, ca_file=None):
    """Inspect an explicitly enabled native orchestrator over verified HTTPS.

    The existing discovery transport enforces TLS hostname validation,
    read-only route allowlisting, protocol identity and response schemas.
    """
    if not isinstance(entry, RegisteredOrchestrator):
        raise TypeError("RegisteredOrchestrator required")
    if not entry.enabled:
        raise ValueError("Orchestrator is disabled")
    return inspect_registered(
        entry,
        resolve_secret=lambda ref: resolve_orchestrator_token(
            ref, root=credential_root
        ),
        connection_factory=connection_factory,
        ca_file=ca_file,
    )
