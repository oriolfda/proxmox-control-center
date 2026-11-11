"""Minimal QA orchestration bridge for disposable deployments only.

No network listener or production binding. Manual validation is explicit.
"""
from dataclasses import dataclass
from . import __name__ as _package_name
from default_deployer.core import SHA, ConfigError, identifier
from default_deployer.recovery import assess_recovery
from default_deployer.test_coordinator import run_disposable_operation


@dataclass(frozen=True)
class QADeployment:
    operation_id: str
    commit: str
    state: str
    validated: bool = False


class QABridge:
    def __init__(self, state_root, project_id, target_id, source, destination,
                 persistence, runner):
        self.state_root = state_root
        self.project_id = identifier(project_id, "project id")
        self.target_id = identifier(target_id, "target id")
        self.source = source
        self.destination = destination
        self.persistence = persistence
        self.runner = runner
        self.deployment = None

    def deploy(self, operation_id, commit, *, execute=False):
        if self.deployment is not None:
            raise ConfigError("Bridge already has a deployment")
        if not isinstance(commit, str) or not SHA.fullmatch(commit):
            raise ConfigError("Exact commit required")
        result = run_disposable_operation(
            self.state_root, self.project_id, self.target_id,
            operation_id, commit, self.source, self.destination,
            self.persistence, self.runner, execute=execute)
        self.deployment = QADeployment(operation_id, commit, result.state)
        return self.deployment

    def status(self):
        journal = assess_recovery(self.state_root, self.project_id, self.target_id)
        return {"journal": journal, "deployment": self.deployment,
                "ready_for_manual_validation": bool(
                    self.deployment is not None
                    and self.deployment.state == "deployed"
                    and journal["last_state"] == "healthy"
                    and not journal["requires_manual_recovery"])}

    def validate(self, operation_id, commit, *, approved=False):
        current = self.status()
        if (not approved or not current["ready_for_manual_validation"]
                or self.deployment.operation_id != operation_id
                or self.deployment.commit != commit):
            raise ConfigError("Explicit matching QA validation required")
        self.deployment = QADeployment(operation_id, commit, "deployed", True)
        return self.deployment
