"""Explicit, read-only registry inspection for PCC native orchestrators.

This is opt-in: inventory rendering never triggers network calls.
"""
import json
from pathlib import Path

from app.orchestration.registry import parse_registry, OrchestratorRegistryError
from app.orchestration.pcc_discovery import inspect_with_pcc_credentials


class RegistryInspectionError(ValueError):
    pass


def inspect_registry_entry(registry_path, orchestrator_id, *,
                           credential_root=None, connection_factory=None, ca_file=None):
    """Inspect exactly one enabled registered entry; never execute actions."""
    try:
        raw = json.loads(Path(registry_path).read_text(encoding="utf-8"))
        registry = parse_registry(raw)
    except (OSError, UnicodeError, ValueError, OrchestratorRegistryError) as exc:
        raise RegistryInspectionError("Registry unavailable or invalid") from exc

    matches = [item for item in registry.entries if item.id == orchestrator_id]
    if not matches:
        raise RegistryInspectionError("Orchestrator not registered")
    entry = matches[0]
    if not entry.enabled:
        raise RegistryInspectionError("Orchestrator disabled")
    return inspect_with_pcc_credentials(
        entry, credential_root=credential_root,
        connection_factory=connection_factory, ca_file=ca_file,
    )
