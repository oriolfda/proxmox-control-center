"""Explicit, read-only native orchestrator connectivity check."""
import os
import re

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.orchestration.registry_inspection import (
    inspect_registry_entry, RegistryInspectionError,
)
from app.orchestration.discovery import SecureDiscoveryError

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
