"""Read-only PCC Default Deployer inventory and recovery diagnostics.

The API never accepts arbitrary filesystem paths and never executes Docker.
"""
import os
import json
import subprocess
import re
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from default_deployer.core import ConfigError, load_config, parse_config
from default_deployer.lab_registration import prepare_candidate, verify_physical_isolation, LAB_ID, TARGET_ID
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


@router.get("/git-qa")
def git_qa_versions():
    """Read current QA branch tips for configured projects; no checkout or deploy."""
    headers = {"Cache-Control": "no-store"}
    config = os.environ.get(_CONFIG_ENV)
    if not config:
        return JSONResponse(headers=headers, content={"ok": True, "configured": False, "versions": []})
    try:
        _, projects = load_config(config)
    except (ConfigError, OSError, ValueError, TypeError, KeyError):
        return JSONResponse(status_code=503, headers=headers,
                            content={"ok": False, "status": "unavailable"})
    versions = []
    for project in sorted(projects.values(), key=lambda p: (p.id, p.target_id)):
        row = {"project_id": project.id, "target_id": project.target_id,
               "branch": project.branch, "commit": None, "available": False}
        if project.branch != "qa":
            row["status"] = "not_qa"
        else:
            try:
                result = subprocess.run(
                    ["git", "-c", "credential.helper=", "ls-remote", "--exit-code",
                     project.repository, "refs/heads/qa"],
                    capture_output=True, text=True, timeout=8, check=False,
                    env={**os.environ, "GIT_TERMINAL_PROMPT": "0",
                         "GIT_CONFIG_NOSYSTEM": "1"})
                match = re.fullmatch(r"([0-9a-f]{40})\s+refs/heads/qa\s*", result.stdout)
                if result.returncode == 0 and match:
                    row["commit"] = match.group(1)
                    row["available"] = True
                    row["status"] = "available"
                else:
                    row["status"] = "unavailable"
            except (OSError, subprocess.TimeoutExpired):
                row["status"] = "unavailable"
        versions.append(row)
    return JSONResponse(headers=headers, content={"ok": True, "configured": True, "versions": versions})


@router.get("/lab-candidate")
def lab_candidate():
    """Redacted offline compatibility check; never persists a candidate."""
    config = os.environ.get(_CONFIG_ENV)
    result = {"project_id": LAB_ID, "target_id": TARGET_ID,
              "registered": None, "deployable": False, "read_only": True,
              "physical_isolation": "not_checked", "registration_enabled": False,
              "authorization": {"required": True, "state": "disabled",
                                "scope": "lab-registration", "schema_version": 1},
              "recovery_enabled": False, "simulation_enabled": True}
    status = "not_configured"
    if config:
        try:
            if not Path(config).is_absolute():
                raise ConfigError("Configuration path must be absolute")
            raw = json.loads(Path(config).read_text(encoding="utf-8"))
            _, projects = parse_config(raw)
            result["registered"] = (LAB_ID, TARGET_ID) in projects
            if result["registered"]:
                status = "registered"
            else:
                try:
                    prepare_candidate(raw)
                    status = "compatible"
                    try:
                        verify_physical_isolation(raw)
                        result["physical_isolation"] = "verified"
                    except ConfigError:
                        result["physical_isolation"] = "not_verified"
                except ConfigError:
                    status = "conflict"
        except (OSError, ValueError, TypeError, KeyError):
            status = "unavailable"
    return JSONResponse(headers={"Cache-Control": "no-store"},
                        content={**result, "status": status})


@router.post("/lab-simulation")
def lab_simulation():
    """Exercise the logical lifecycle with synthetic data only, in memory."""
    from default_deployer.lab_transaction import digest
    original = b'{"schema_version":1,"targets":[],"projects":[]}'
    candidate = prepare_candidate(json.loads(original))["candidate"]
    payload = json.dumps(candidate, sort_keys=True).encode()
    _, projects = parse_config(json.loads(payload))
    if (LAB_ID, TARGET_ID) not in projects:
        raise ConfigError("Synthetic binding missing")
    backup = bytes(original)
    restored = bytes(backup)
    parse_config(json.loads(restored))
    return JSONResponse(headers={"Cache-Control": "no-store"}, content={
        "status": "succeeded", "mode": "synthetic_memory",
        "steps": ["candidate_validated", "authorization_simulated",
                  "backup_simulated", "registration_simulated", "recovery_simulated"],
        "restored_exactly": digest(restored) == digest(original),
        "registered": False, "deployable": False,
        "registration_enabled": False, "physical_isolation_checked": False,
        "filesystem_transaction_checked": False,
    })
