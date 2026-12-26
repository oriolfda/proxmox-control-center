"""Live lifecycle policy for the built-in orchestrator, using PCC-owned inventory."""
import json
import os
from pathlib import Path
from default_deployer.core import load_config, identifier, SHA

def inventory(config):
    _, projects = load_config(config)
    return [{"project_id": p.id, "target_id": p.target_id, "branch": p.branch}
            for p in projects.values()]

def coordinate(config, payload):
    if not isinstance(payload, dict) or set(payload) != {"project_id", "target_id", "action", "commit"}:
        raise ValueError("Invalid intent")
    pid = identifier(payload["project_id"], "project id")
    tid = identifier(payload["target_id"], "target id")
    action, commit = payload["action"], payload["commit"]
    if not isinstance(commit, str) or not SHA.fullmatch(commit):
        raise ValueError("Exact commit required")
    _, projects = load_config(config)
    qa = [p for p in projects.values() if p.id == pid and p.target_id.startswith("test-") and p.branch == "qa"]
    target = projects.get((pid, tid))
    if action in ("deploy", "approve"):
        allowed = target is not None and target.target_id.startswith("test-") and target.branch == "qa"
    elif action == "promote":
        allowed = target is not None and tid.startswith("prod-") and target.branch == "main" and len([p for p in qa if p.repository == target.repository]) == 1
    elif action == "move":
        live = [p for p in projects.values() if p.id == pid and p.target_id.startswith("prod-")]
        allowed = (len(qa) == len(live) == 1 and tid.startswith("prod-") and target is None
                   and live[0].branch == "main" and live[0].repository == qa[0].repository
                   and tid[5:] != qa[0].target_id[5:])
    elif action == "install":
        plan = json.loads((Path(config).parent / "production-plans.json").read_text())[pid]
        allowed = len(qa) == 1 and not any(p.id == pid and p.target_id.startswith("prod-") for p in projects.values()) and tid == "prod-" + plan["host"] and plan["branch"] == "main"
    else:
        allowed = False
    if not allowed:
        raise ValueError("Lifecycle action denied")
    return {"accepted": True, **payload}

def require_coordination(project_id, target_id, action, commit):
    # Standalone/test installations retain their existing explicit execution gates.
    if os.environ.get("PCC_NATIVE_COORDINATION") != "1":
        return
    intent = dict(project_id=project_id, target_id=target_id, action=action, commit=commit)
    try:
        result = coordinate(os.environ["PCC_DEPLOYER_CONFIG_FILE"], intent)
        if result != {"accepted": True, **intent}:
            raise ValueError("Coordination denied")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise RuntimeError("Default Orchestrator coordination unavailable") from exc
