"""Read-only PCC orchestrator protocol v1 contract.

No HTTP listener, SSH execution or deployment side effects.
"""
from dataclasses import dataclass
import re



PROTOCOL_VERSION = "1.0"
_ID = re.compile(r"^[a-z][a-z0-9-]{0,62}$")
_SHA = re.compile(r"^[0-9a-f]{40}$")
ACTIONS = frozenset({"prepare", "deploy", "approve"})
STATES = frozenset({"queued", "running", "succeeded", "failed", "unknown", "cancelled"})


class ContractError(ValueError):
    pass


def _id(value, name):
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ContractError(f"Invalid {name}")
    return value


@dataclass(frozen=True)
class ProjectBinding:
    project_id: str
    environment_id: str
    target_id: str
    repository_url: str
    branch: str
    allowed_actions: frozenset[str]


def parse_binding(raw, settings):
    if not isinstance(raw, dict):
        raise ContractError("Binding must be an object")
    expected = {"project_id", "environment_id", "target_id",
                "repository_url", "branch", "allowed_actions"}
    if set(raw) != expected:
        raise ContractError("Missing or unknown binding fields")
    project = _id(raw["project_id"], "project_id")
    environment = _id(raw["environment_id"], "environment_id")
    target_id = _id(raw["target_id"], "target_id")
    target = next((t for t in settings.targets if t.id == target_id), None)
    if target is None:
        raise ContractError("Target not configured")
    repo = raw["repository_url"]
    if (not isinstance(repo, str) or not repo.startswith("https://")
            or len(repo) > 2048 or any(c.isspace() for c in repo)):
        raise ContractError("Repository must use HTTPS")
    branch = raw["branch"]
    if (not isinstance(branch, str) or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9._/-]{0,127}", branch)
            or ".." in branch or "//" in branch or branch.endswith(("/", ".", ".lock"))
            or branch.startswith("-")):
        raise ContractError("Invalid branch")
    actions = raw["allowed_actions"]
    if (not isinstance(actions, list) or not actions
            or any(not isinstance(a, str) or a not in ACTIONS for a in actions)
            or len(set(actions)) != len(actions)):
        raise ContractError("Invalid allowed_actions")
    if not set(actions).issubset(target.actions):
        raise ContractError("Binding exceeds target permissions")
    return ProjectBinding(project, environment, target_id, repo, branch,
                          frozenset(actions))


def resolve_binding(bindings, project_id, environment_id):
    _id(project_id, "project_id")
    _id(environment_id, "environment_id")
    found = [b for b in bindings if b.project_id == project_id
             and b.environment_id == environment_id]
    if len(found) != 1:
        raise ContractError("Binding absent or ambiguous")
    return found[0]


def authorize_plan(binding: ProjectBinding, action, expected_commit=None):
    """Policy precheck only. NOT caller authentication or deployment authorization."""
    if action not in binding.allowed_actions:
        raise ContractError("Action denied")
    if action in ("deploy", "approve"):
        if not isinstance(expected_commit, str) or not _SHA.fullmatch(expected_commit):
            raise ContractError("Exact expected commit required")
    elif expected_commit is not None:
        raise ContractError("Unexpected expected commit")
    return True


def capabilities(settings):
    """Stable JSON-ready descriptor for future authenticated GET /v1/capabilities."""
    return {
        "protocol_version": PROTOCOL_VERSION,
        "orchestrator_id": settings.orchestrator_id,
        "adapter_kinds": ["ssh"],
        "actions": sorted(ACTIONS),
        "operation_states": sorted(STATES),
        "features": {
            "read_only_discovery": True,
            "execution_api_available": False,
            "approval_api_available": False,
            "idempotent_operations": False,
        },
    }


def health(settings):
    """Static readiness descriptor, not a live target or credential health check."""
    return {
        "protocol_version": PROTOCOL_VERSION,
        "orchestrator_id": settings.orchestrator_id,
        "status": "configuration_valid",
        "live_target_verified": False,
    }
