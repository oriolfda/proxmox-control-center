"""Read-only PCC Default Deployer capability reporting. No execution routes."""
from fastapi import APIRouter

router = APIRouter(prefix="/api/deployer", tags=["deployer"])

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
