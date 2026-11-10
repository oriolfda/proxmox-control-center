"""Pure, fail-closed orchestration operation planning.

A plan is a validated intent, not permission to execute it.
No network, SSH, Docker, filesystem writes, or deployment side effects.
"""
from dataclasses import dataclass
import hashlib
import json

from app.orchestration.contracts import (
    ProjectBinding, ContractError, authorize_plan, resolve_binding,
)

@dataclass(frozen=True)
class OperationPlan:
    plan_id: str
    project_id: str
    environment_id: str
    target_id: str
    repository_url: str
    branch: str
    action: str
    expected_commit: str | None
    mode: str = "simulation"
    execution_authorized: bool = False

    def public_dict(self):
        return {
            "plan_id": self.plan_id,
            "project_id": self.project_id,
            "environment_id": self.environment_id,
            "target_id": self.target_id,
            "repository_url": self.repository_url,
            "branch": self.branch,
            "action": self.action,
            "expected_commit": self.expected_commit,
            "mode": self.mode,
            "execution_authorized": self.execution_authorized,
        }


def plan_operation(bindings, *, project_id, environment_id, action,
                   expected_commit=None):
    """Validate exact project binding and policy; return a deterministic dry-run plan.

    The plan ID identifies intent, not an execution attempt. A future execution
    layer must authenticate, authorize, and generate its own operation ID.
    """
    if not isinstance(bindings, (list, tuple)) or any(
            not isinstance(item, ProjectBinding) for item in bindings):
        raise ContractError("Validated project bindings required")
    binding = resolve_binding(bindings, project_id, environment_id)
    if not isinstance(action, str) or action not in ("prepare", "deploy", "approve"):
        raise ContractError("Unsupported operation")
    authorize_plan(binding, action, expected_commit)
    intent = {
        "project_id": binding.project_id,
        "environment_id": binding.environment_id,
        "target_id": binding.target_id,
        "repository_url": binding.repository_url,
        "branch": binding.branch,
        "action": action,
        "expected_commit": expected_commit,
    }
    digest = hashlib.sha256(json.dumps(
        intent, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")).hexdigest()[:24]
    return OperationPlan(plan_id="plan-" + digest, **intent)
