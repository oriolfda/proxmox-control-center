"""Offline preflight for an inert example. Does not contact Docker, Git or a host."""
import json
from pathlib import Path
from default_deployer.core import ConfigError, parse_config


def check_example(path):
    path = Path(path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    targets, projects = parse_config(raw)
    if len(targets) != 1 or len(projects) != 1:
        raise ConfigError("Lab example must contain exactly one binding")
    (project_id, target_id), project = next(iter(projects.items()))
    target = targets[target_id]
    if (project_id != "test-qa-suite-default-lab" or target_id != "test-qa"
            or target.environment != "test" or project.branch != "qa"
            or project.persistence or not project.repository.endswith(".invalid/Uriester/qa-suite-default-lab.git")
            or project.deployment_path.parent != target.deployment_root
            or project.runtime_path.parent != target.runtime_root):
        raise ConfigError("Example violates disposable lab constraints")
    return {"project_id": project_id, "target_id": target_id, "valid": True,
            "configured": False, "deployable": False}


if __name__ == "__main__":
    example = Path(__file__).resolve().parent / "qa-suite-default-lab" / "default-deployer.config.example.json"
    print(json.dumps(check_example(example), sort_keys=True))
