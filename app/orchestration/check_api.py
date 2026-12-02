"""Explicit, read-only native orchestrator connectivity check."""
import os
import re

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.orchestration.registry_inspection import (
    inspect_registry_entry, RegistryInspectionError,
)
from app.orchestration.discovery import SecureDiscoveryError
from app.orchestration.simulation_probe import probe_rejected_plan, SimulationEndpointNotSupported
from app.orchestration.registry import parse_registry
import json
from pathlib import Path

router = APIRouter()
_ID = re.compile(r"^[a-z][a-z0-9-]{0,62}$")


@router.get("/api/orchestrators/native/{orchestrator_id}/check")
def check_native_orchestrator(orchestrator_id: str):
    """No secrets or detailed transport errors are returned to the caller."""
    headers = {"Cache-Control": "no-store"}
    if not _ID.fullmatch(orchestrator_id):
        return JSONResponse(status_code=400, headers=headers, content={
            "ok": False, "status": "invalid_id",
        })
    if orchestrator_id == "default" and os.environ.get("PCC_NATIVE_COORDINATION") == "1":
        from app.orchestration.lifecycle import inventory
        try:
            bindings = inventory(os.environ["PCC_DEPLOYER_CONFIG_FILE"])
        except (OSError, ValueError, KeyError, TypeError):
            return JSONResponse(status_code=503, headers=headers, content={"ok": False, "id": orchestrator_id, "status": "unavailable", "stage": "local_inventory"})
        return JSONResponse(headers=headers, content={"ok": True, "id": orchestrator_id, "status": "reachable", "integrated": True, "project_count": len({b["project_id"] for b in bindings}), "binding_count": len(bindings), "read_only": True, "runtime_identity_verified": True, "native_v1_compatible": False})
    path = os.environ.get(
        "PCC_ORCHESTRATOR_REGISTRY_FILE",
        "/app/data/orchestrators/registry.json",
    )
    try:
        snapshot = inspect_registry_entry(
            path, orchestrator_id,
            ca_file=os.environ.get("PCC_ORCHESTRATOR_CA_FILE") or None,
        )
    except (RegistryInspectionError, SecureDiscoveryError, ValueError, OSError):
        return JSONResponse(status_code=503, headers=headers, content={
            "ok": False, "id": orchestrator_id, "status": "unavailable",
        })
    return JSONResponse(headers=headers, content={
        "ok": True, "id": orchestrator_id, "status": "reachable",
        "native_v1_compatible": True,
        "discovery_verified": True,
        "protocol_identity_verified": True,
        "runtime_identity_verified": False,
        "read_only": True,
        "project_count": len(snapshot["projects"]["bindings"]),
    })

@router.get("/api/orchestrators/native/{orchestrator_id}/simulation-probe")
def check_native_simulation(orchestrator_id: str):
    """Opt-in negative probe. Never creates a project or executes a plan."""
    headers = {"Cache-Control": "no-store"}
    if not _ID.fullmatch(orchestrator_id):
        return JSONResponse(status_code=400, headers=headers,
                            content={"ok": False, "status": "invalid_id"})
    path = os.environ.get(
        "PCC_ORCHESTRATOR_REGISTRY_FILE",
        "/app/data/orchestrators/registry.json",
    )
    def failure(stage, status="unavailable"):
        return JSONResponse(status_code=503, headers=headers,
                            content={"ok": False, "id": orchestrator_id,
                                     "status": status, "stage": stage,
                                     "diagnostic_version": 2})

    try:
        registry = parse_registry(json.loads(Path(path).read_text(encoding="utf-8")))
        matches = [item for item in registry.entries
                   if item.id == orchestrator_id and item.enabled]
        if len(matches) != 1:
            raise ValueError("Orchestrator not available")
        entry = matches[0]
    except (OSError, UnicodeError, ValueError):
        return failure("registry")

    try:
        snapshot = inspect_registry_entry(
            path, orchestrator_id,
            ca_file=os.environ.get("PCC_ORCHESTRATOR_CA_FILE") or None,
        )
    except (RegistryInspectionError, SecureDiscoveryError, ValueError, OSError):
        return failure("discovery")

    try:
        if any(binding["project_id"] == "pcc-probe-unregistered"
               for binding in snapshot["projects"]["bindings"]):
            return failure("reserved_identifier")
    except (KeyError, TypeError, ValueError):
        return failure("inventory")

    try:
        result = probe_rejected_plan(
            entry, ca_file=os.environ.get("PCC_ORCHESTRATOR_CA_FILE") or None,
        )
    except SimulationEndpointNotSupported:
        return failure("plan_request", "endpoint_not_supported")
    except (SecureDiscoveryError, ValueError, OSError):
        return failure("plan_request")
    return JSONResponse(headers=headers, content={
        "ok": True, "id": orchestrator_id, "status": "simulation_probe_passed", "diagnostic_version": 2,
        **result,
    })
