"""Read-only Projects API.

Configuration and credential management are intentionally not exposed over
HTTP until PCC provides authenticated administrative access.
"""
from fastapi import APIRouter, HTTPException, Body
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
async def project_action(project: str, action: str, body: dict | None = Body(default=None)):
    if action not in ("prepare", "deploy", "approve"):
        raise HTTPException(status_code=404, detail="Unsupported action")
    try:
        snapshot = await read_project_inventory(site_config_store.SITE_CONFIG)
        projects = snapshot.get("projects", [])
        item = next((p for p in projects if p.get("id") == project and p.get("manifest") == "valid"), None)
        if item is None or action not in item.get("available_actions", []):
            raise HTTPException(status_code=403, detail="Project action not authorized")
        if action == "approve":
            # A newer observed QA revision invalidates approval of the old T01 build.
            qa_commit = item.get("qa_commit")
            if qa_commit is not None and qa_commit != item.get("deployed_commit"):
                raise HTTPException(status_code=409, detail="New QA commit pending deployment")
            expected_sha = (body or {}).get("expected_sha")
            if expected_sha != item.get("deployed_commit") or not isinstance(expected_sha, str):
                raise HTTPException(status_code=409, detail="T01 commit has changed")
        else:
            if body and "expected_sha" in body:
                raise HTTPException(status_code=400, detail="Unexpected approval SHA")
            expected_sha = None
        result = await run_project_action(site_config_store.SITE_CONFIG, action, project, expected_sha=expected_sha)
    except ProjectSourceError:
        return JSONResponse(status_code=503, content={"ok": False, "error": "Project action unavailable"}, headers={"Cache-Control": "no-store"})
    return JSONResponse(status_code=202 if result.get("accepted") else (200 if result.get("ok") else 409), content=result, headers={"Cache-Control": "no-store"})
