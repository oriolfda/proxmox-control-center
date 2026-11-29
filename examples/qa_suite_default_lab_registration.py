"""Offline candidate only: no writes, network, Docker or active registration."""
from copy import deepcopy
from pathlib import Path

from default_deployer.core import ConfigError, parse_config

LAB_ID = "test-qa-suite-default-lab"
TARGET_ID = "test-qa"
ROOT = Path("/srv/pcc-disposable-lab")
REPOSITORY = "https://forgejo.example.invalid/Uriester/qa-suite-default-lab.git"


def _overlap(a, b):
    return a == b or a in b.parents or b in a.parents


def prepare_candidate(active):
    """Return an inert candidate, refusing collisions with existing bindings."""
    targets, projects = parse_config(active)
    if TARGET_ID in targets or any(p.id == LAB_ID for p in projects.values()):
        raise ConfigError("Lab identity already exists")
    for target in targets.values():
        for path in (target.deployment_root, target.runtime_root):
            if _overlap(ROOT, path):
                raise ConfigError("Lab root overlaps an existing target")
    for project in projects.values():
        for path in (project.deployment_path, project.runtime_path):
            if _overlap(ROOT, path):
                raise ConfigError("Lab root overlaps an existing project")
    candidate = deepcopy(active)
    candidate["targets"].append({
        "id": TARGET_ID, "environment": "test",
        "deployment_root": str(ROOT / "deployments"),
        "runtime_root": str(ROOT / "runtime"),
    })
    candidate["projects"].append({
        "id": LAB_ID, "target_id": TARGET_ID, "repository": REPOSITORY,
        "branch": "qa", "deployment_path": str(ROOT / "deployments" / LAB_ID),
        "runtime_path": str(ROOT / "runtime" / LAB_ID),
        "compose_file": "compose.yaml", "env_file": ".env", "persistence": [],
    })
    parse_config(candidate)
    return {"candidate": candidate, "registered": False, "deployable": False}
