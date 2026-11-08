"""Project inventory API and configuration, without deployment actions."""
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

import app.site_config as site_config_store
from app.credential_store import (
    set_credential, delete_credential, snapshot_credential,
    restore_credential_snapshot,
)
from app.project_provider import (
    PROJECT_CREDENTIAL_REF, public_project_source, read_project_inventory,
)
from app.project_sources import ProjectSourceError, validate_endpoint

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get("/source")
async def project_source_status():
    return {"ok": True, "source": public_project_source(site_config_store.SITE_CONFIG)}


@router.put("/source")
async def configure_project_source(request: Request):
    """Save a verified-format HTTPS endpoint; do not store secrets here."""
    try:
        body = await request.json()
        if not isinstance(body, dict) or set(body) != {"endpoint"}:
            raise ValueError("Expected endpoint only.")
        endpoint = validate_endpoint(body["endpoint"])
    except (ValueError, TypeError):
        return JSONResponse(status_code=400, content={"ok": False, "error": "A valid HTTPS project endpoint is required."})
    updated = site_config_store.SITE_CONFIG.with_provider_config(
        "projects", {"endpoint": endpoint},
    )
    site_config_store.save_site_config(updated)
    site_config_store.activate_site_config(updated)
    return {"ok": True, "source": public_project_source(updated)}


@router.put("/source/credential")
async def configure_project_credential(request: Request):
    """Store bearer token in the existing secret store, never in site config."""
    try:
        body = await request.json()
        if not isinstance(body, dict) or set(body) != {"token"}:
            raise ValueError("Expected token only.")
        token = body["token"]
        if not isinstance(token, str) or not token.strip() or len(token) > 4096 or any(ord(c) < 33 or ord(c) == 127 for c in token):
            raise ValueError("Invalid token.")
    except (ValueError, TypeError):
        return JSONResponse(status_code=400, content={"ok": False, "error": "A non-empty bearer token is required."})
    snapshot = snapshot_credential(PROJECT_CREDENTIAL_REF)
    try:
        set_credential(
            PROJECT_CREDENTIAL_REF, {"token": token},
            kind="bearer-token", label="Project orchestrator",
            validation_status="unverified",
        )
    except Exception:
        restore_credential_snapshot(PROJECT_CREDENTIAL_REF, snapshot)
        raise
    return {"ok": True, "source": public_project_source(site_config_store.SITE_CONFIG)}


@router.delete("/source/credential")
async def remove_project_credential():
    removed = delete_credential(PROJECT_CREDENTIAL_REF)
    return {"ok": True, "removed": removed, "source": public_project_source(site_config_store.SITE_CONFIG)}


@router.get("")
async def project_inventory():
    try:
        snapshot = await read_project_inventory(site_config_store.SITE_CONFIG)
    except ProjectSourceError:
        return JSONResponse(
            status_code=503,
            content={"ok": False, "error": "Project inventory unavailable or not configured."},
            headers={"Cache-Control": "no-store"},
        )
    return JSONResponse(
        content={"ok": True, **snapshot},
        headers={"Cache-Control": "no-store"},
    )
