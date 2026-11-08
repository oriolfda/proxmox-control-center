"""Read-only Projects API.

Configuration and credential management are intentionally not exposed over
HTTP until PCC provides authenticated administrative access.
"""
from fastapi import APIRouter
from fastapi.responses import JSONResponse

import app.site_config as site_config_store
from app.project_provider import public_project_source, read_project_inventory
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
