"""In-process QA deployment and durable manual validation bridge.

No remote API, automatic promotion or production target integration.
"""
from dataclasses import dataclass
from default_deployer.core import SHA, ConfigError, identifier
from default_deployer.recovery import assess_recovery, _read_rows, _operations_path, FINAL
from default_deployer.safety import safe_state_root, binding_lock
from default_deployer.test_coordinator import run_disposable_operation
from .qa_approval_store import approve_qa, read_qa_approval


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

    def _latest(self):
        root = safe_state_root(self.state_root)
        with binding_lock(root, self.project_id, self.target_id):
            rows = _read_rows(_operations_path(root, self.project_id, self.target_id))
        if not rows:
            return None
        row = rows[-1]
        if row["state"] != "healthy":
            return QADeployment(row["operation_id"], row["commit"], row["state"])
        approved = read_qa_approval(self.state_root, self.project_id,
                                   self.target_id, row["operation_id"], row["commit"])
        return QADeployment(row["operation_id"], row["commit"], "deployed",
                            validated=approved is not None)

    def deploy(self, operation_id, commit, *, execute=False):
        if not isinstance(commit, str) or not SHA.fullmatch(commit):
            raise ConfigError("Exact commit required")
        result = run_disposable_operation(
            self.state_root, self.project_id, self.target_id,
            operation_id, commit, self.source, self.destination,
            self.persistence, self.runner, execute=execute)
        return QADeployment(operation_id, commit, result.state)

    def status(self):
        journal = assess_recovery(self.state_root, self.project_id, self.target_id)
        deployment = self._latest()
        return {"journal": journal, "deployment": deployment,
                "ready_for_manual_validation": bool(
                    deployment is not None and deployment.state == "deployed"
                    and not deployment.validated
                    and journal["last_state"] == "healthy"
                    and not journal["requires_manual_recovery"])}

    def validate(self, operation_id, commit, *, approved=False):
        current = self.status()
        deployment = current["deployment"]
        if (not approved or not current["ready_for_manual_validation"]
                or deployment.operation_id != operation_id
                or deployment.commit != commit):
            raise ConfigError("Explicit matching QA validation required")
        approve_qa(self.state_root, self.project_id, self.target_id,
                   operation_id, commit, approved=True)
        return QADeployment(operation_id, commit, "deployed", True)
