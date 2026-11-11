"""Read-only PCC Default Deployer inventory and recovery diagnostics.

The API never accepts arbitrary filesystem paths and never executes Docker.
"""
import os
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from default_deployer.core import ConfigError, load_config
from default_deployer.recovery import RecoveryError, assess_recovery

router = APIRouter(prefix="/api/deployer", tags=["deployer"])
_CONFIG_ENV = "PCC_DEPLOYER_CONFIG_FILE"
_STATE_ENV = "PCC_DEPLOYER_STATE_ROOT"


@router.get("/capabilities")
def capabilities():
    return {
        "engine": "default-deployer",
        "bundled": True,
        "schema_version": 1,
        "configuration_validation": True,
        "git_prepare_library": True,
        "compose_preflight_library": True,
        "transaction_prototype": True,
        "recovery_assessment_library": True,
        "live_deployment_enabled": False,
        "automatic_recovery_enabled": False,
        "remote_api_enabled": False,
    }


@router.get("/inventory")
def inventory():
    """Show configured bindings without exposing repositories, paths or secrets."""
    headers = {"Cache-Control": "no-store"}
    config = os.environ.get(_CONFIG_ENV)
    state_root = os.environ.get(_STATE_ENV)
    if not config or not state_root:
        return JSONResponse(headers=headers, content={
            "ok": True, "configured": False, "bindings": [], "read_only": True,
        })
    try:
        if not Path(config).is_absolute() or not Path(state_root).is_absolute():
            raise ConfigError("Configuration paths must be absolute")
        targets, projects = load_config(config)
        bindings = []
        for project in projects.values():
            status = assess_recovery(state_root, project.id, project.target_id)
            bindings.append({
                "project_id": project.id,
                "target_id": project.target_id,
                "requires_manual_recovery": status["requires_manual_recovery"],
                "operations": status["operations"],
                "last_state": status["last_state"],
            })
        bindings.sort(key=lambda item: (item["project_id"], item["target_id"]))
    except (ConfigError, RecoveryError, OSError, ValueError, TypeError, KeyError):
        return JSONResponse(status_code=503, headers=headers, content={
            "ok": False, "configured": True, "status": "unavailable",
            "read_only": True,
        })
    return JSONResponse(headers=headers, content={
        "ok": True, "configured": True, "bindings": bindings,
        "target_count": len(targets), "read_only": True,
    })
