"""PCC QA status and explicitly gated approval API. Never deploys or promotes."""
import hmac
import os

from fastapi import APIRouter, Header, Request
from fastapi.responses import JSONResponse

from default_deployer.core import ConfigError, SHA, identifier, load_config
from default_deployer.recovery import RecoveryError, assess_recovery, _read_rows, _operations_path
from default_deployer.safety import safe_state_root, binding_lock
from .qa_approval_store import approve_qa, read_qa_approval

router = APIRouter(prefix="/api/orchestrators/default/qa", tags=["orchestrator-qa"])
HEADERS = {"Cache-Control": "no-store"}


def _binding(project_id, target_id):
    identifier(project_id, "project id")
    identifier(target_id, "target id")
    config = os.environ.get("PCC_DEPLOYER_CONFIG_FILE")
    root = os.environ.get("PCC_DEPLOYER_STATE_ROOT")
    if not config or not root:
        raise ConfigError("QA state not configured")
    _, projects = load_config(config)
    if (project_id, target_id) not in projects:
        raise ConfigError("Unknown binding")
    return root


def _remote_enabled(target_id):
    from app.deployer_environments import environments
    try:
        return target_id.startswith("test-") and target_id[5:] in environments()
    except (KeyError, OSError, ValueError):
        return False


def _snapshot(root, project_id, target_id):
    journal = assess_recovery(root, project_id, target_id)
    state = safe_state_root(root)
    with binding_lock(state, project_id, target_id):
        rows = _read_rows(_operations_path(state, project_id, target_id))
    latest = rows[-1] if rows else None
    validated = False
    if latest and latest["state"] == "healthy":
        validated = read_qa_approval(root, project_id, target_id,
                                     latest["operation_id"], latest["commit"]) is not None
    return {"ok": True, "project_id": project_id, "target_id": target_id,
            "operation_id": latest["operation_id"] if latest else None,
            "commit": latest["commit"] if latest else None,
            "state": latest["state"] if latest else None,
            "validated": validated,
            "ready_for_manual_validation": bool(latest and latest["state"] == "healthy"
                                                and not validated and not journal["requires_manual_recovery"]),
            "requires_manual_recovery": journal["requires_manual_recovery"],
            "deployment_execution_enabled": _remote_enabled(target_id),
            "production_promotion_enabled": False}


def _unavailable():
    return JSONResponse(status_code=503, headers=HEADERS,
                        content={"ok": False, "status": "unavailable"})


@router.get("/{project_id}/{target_id}")
def qa_status(project_id: str, target_id: str):
    try:
        return JSONResponse(headers=HEADERS, content=_snapshot(
            _binding(project_id, target_id), project_id, target_id))
    except (ConfigError, RecoveryError, OSError, ValueError, TypeError, KeyError, RuntimeError):
        return _unavailable()


@router.post("/{project_id}/{target_id}/approve")
def qa_approve(project_id: str, target_id: str, payload: dict,
               x_pcc_qa_approval_token: str | None = Header(default=None), request: Request = None):
    # No approval API without an explicit enablement and a dedicated secret.
    expected = os.environ.get("PCC_QA_APPROVAL_TOKEN", "")
    if not (_remote_enabled(target_id) and request is not None and request.headers.get("origin") == str(request.base_url).rstrip("/")) and (os.environ.get("PCC_QA_APPROVAL_API_ENABLED") != "1"
            or len(expected) < 32
            or not isinstance(x_pcc_qa_approval_token, str)
            or not hmac.compare_digest(x_pcc_qa_approval_token, expected)):
        return JSONResponse(status_code=403, headers=HEADERS,
                            content={"ok": False, "status": "forbidden"})
    if set(payload) != {"operation_id", "commit", "approved"} or payload["approved"] is not True:
        return JSONResponse(status_code=400, headers=HEADERS,
                            content={"ok": False, "status": "invalid_approval"})
    try:
        root = _binding(project_id, target_id)
        snapshot = _snapshot(root, project_id, target_id)
        if (not snapshot["ready_for_manual_validation"]
                or payload["operation_id"] != snapshot["operation_id"]
                or payload["commit"] != snapshot["commit"]):
            return JSONResponse(status_code=409, headers=HEADERS,
                                content={"ok": False, "status": "not_approvable"})
        approve_qa(root, project_id, target_id, payload["operation_id"],
                   payload["commit"], approved=True)
        return JSONResponse(headers=HEADERS, content=_snapshot(root, project_id, target_id))
    except (ConfigError, RecoveryError, OSError, ValueError, TypeError, KeyError):
        return _unavailable()


@router.post("/{project_id}/{target_id}/deploy-test")
def qa_deploy_test(project_id: str, target_id: str, payload: dict,
                   x_pcc_qa_approval_token: str | None = Header(default=None), request: Request = None):
    """Deploy a pre-staged snapshot only within a dedicated disposable sandbox.

    No git fetch, SSH, production binding or remote Docker endpoint.
    """
    from pathlib import Path
    from default_deployer.docker_test_runner import DockerTestRunner
    from default_deployer.test_coordinator import run_disposable_operation
    from default_deployer.transaction import TransactionError

    expected = os.environ.get("PCC_QA_APPROVAL_TOKEN", "")
    if not (_remote_enabled(target_id) and request is not None and request.headers.get("origin") == str(request.base_url).rstrip("/")) and (os.environ.get("PCC_QA_TEST_DEPLOY_API_ENABLED") != "1"
            or len(expected) < 32 or not isinstance(x_pcc_qa_approval_token, str)
            or not hmac.compare_digest(x_pcc_qa_approval_token, expected)):
        return JSONResponse(status_code=403, headers=HEADERS,
                            content={"ok": False, "status": "forbidden"})
    if set(payload) != {"operation_id", "commit", "confirmed"} or payload["confirmed"] is not True:
        return JSONResponse(status_code=400, headers=HEADERS,
                            content={"ok": False, "status": "invalid_request"})
    try:
        root = _binding(project_id, target_id)
        _, projects = load_config(os.environ["PCC_DEPLOYER_CONFIG_FILE"])
        project = projects[project_id, target_id]
        sandbox = Path(os.environ["PCC_QA_TEST_SANDBOX_ROOT"]).resolve(strict=True)
        destination = project.deployment_path
        if (destination.resolve().parent != sandbox
                or not project_id.startswith("test-")
                or not target_id.startswith("test-")):
            raise ConfigError("Only explicitly configured disposable test bindings supported")
        # Prepare from the configured Git repository, verifying its branch tip and HEAD.
        # The Deployer source directory is generated by prepare(), not caller supplied.
        from default_deployer.prepare import PreparationError, prepare
        from pathlib import Path
        import subprocess
        from default_deployer.core import SHA
        commit = payload["commit"]
        if not isinstance(commit, str) or not SHA.fullmatch(commit):
            raise ConfigError("Exact commit SHA required")
        if project.branch != "qa":
            raise ConfigError("Only QA branch permitted")
        prepare(os.environ["PCC_DEPLOYER_CONFIG_FILE"], root, project_id,
                target_id, commit, execute=True)
        source = Path(root) / (project_id + "--" + target_id + ".source")
        # A Git checkout contains a .git directory. Build an export without Git
        # metadata and without symlinks; transaction consumes only this export.
        import shutil
        import tempfile
        export_root = Path(tempfile.mkdtemp(prefix=".pcc-export-", dir=sandbox))
        source_export = export_root / "source"
        source_export.mkdir()
        try:
            for entry in source.iterdir():
                if entry.name == ".git":
                    continue
                if entry.is_symlink():
                    raise ConfigError("Symlink in prepared source")
                if entry.is_dir():
                    shutil.copytree(entry, source_export / entry.name, symlinks=True)
                else:
                    shutil.copy2(entry, source_export / entry.name)
            if any(item.is_symlink() for item in source_export.rglob("*")):
                raise ConfigError("Nested symlink in prepared source")
            if _remote_enabled(target_id):
                from app.deployer_remote import RemoteRunner
                runner = RemoteRunner(target_id, project_id)
                destination.mkdir(mode=0o700, exist_ok=True)
            else:
                runner = DockerTestRunner(sandbox, "pcc-test-" + project_id, execute=True)
            result = run_disposable_operation(
                root, project_id, target_id, payload["operation_id"], commit,
                source_export, destination, project.persistence, runner, execute=True)
        finally:
            shutil.rmtree(export_root)
        return JSONResponse(headers=HEADERS, content={
            "ok": True, "operation_id": payload["operation_id"],
            "commit": payload["commit"], "state": result.state,
            "validated": False, "production_promotion_enabled": False})
    except (ConfigError, PreparationError, RecoveryError, TransactionError, OSError, ValueError,
            TypeError, KeyError):
        return _unavailable()
