"""Live lifecycle policy for the built-in orchestrator, using PCC-owned inventory."""
import json
import os
import ssl
import urllib.request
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
        token = Path("/app/data/orchestration/default-token").read_text().strip()
        context = ssl.create_default_context(cafile=os.environ["PCC_ORCHESTRATOR_CA_FILE"])
        request = urllib.request.Request("https://default-orchestrator:8789/v1/coordinate",
            data=json.dumps(intent).encode(), headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(request, context=context, timeout=5) as response:
            result = json.load(response)
        if result != {"accepted": True, **intent}:
            raise ValueError("Coordination denied")
    except (OSError, ValueError, KeyError) as exc:
        raise RuntimeError("Default Orchestrator coordination unavailable") from exc
