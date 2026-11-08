"""Read-only Projects API.

Configuration and credential management are intentionally not exposed over
HTTP until PCC provides authenticated administrative access.
"""
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

import app.site_config as site_config_store
from app.project_provider import public_project_source, read_project_inventory, read_project_operation, run_project_action
from app.project_sources import ProjectSourceError

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get("/source")
async def project_source_status():
    return {"ok": True, "source": public_project_source(site_config_store.SITE_CONFIG)}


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


@router.get("/operations/{operation_id}")
async def project_operation(operation_id: str):
    try:
        operation = await read_project_operation(site_config_store.SITE_CONFIG, operation_id)
    except (ProjectSourceError, ValueError):
        return JSONResponse(status_code=503, content={"ok": False, "error": "Operation unavailable"}, headers={"Cache-Control": "no-store"})
    return JSONResponse(content={"ok": True, **operation}, headers={"Cache-Control": "no-store"})


@router.post("/{project}/{action}")
async def project_action(project: str, action: str):
    if action not in ("prepare", "deploy", "approve"):
        raise HTTPException(status_code=404, detail="Unsupported action")
    try:
        snapshot = await read_project_inventory(site_config_store.SITE_CONFIG)
        projects = snapshot.get("projects", [])
        if not any(p.get("id") == project and p.get("manifest") == "valid" for p in projects):
            raise HTTPException(status_code=404, detail="Project not authorized")
        result = await run_project_action(site_config_store.SITE_CONFIG, action, project)
    except ProjectSourceError:
        return JSONResponse(status_code=503, content={"ok": False, "error": "Project action unavailable"}, headers={"Cache-Control": "no-store"})
    return JSONResponse(status_code=202 if result.get("accepted") else (200 if result.get("ok") else 409), content=result, headers={"Cache-Control": "no-store"})
