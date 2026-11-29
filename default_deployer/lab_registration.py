"""Offline candidate only: no writes, network, Docker or active registration."""
from copy import deepcopy
from pathlib import Path
import stat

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


def _physical_directory(path):
    """Inspect existing components without accepting symlinks or missing paths."""
    cursor = Path("/")
    for part in path.parts[1:]:
        cursor = cursor / part
        mode = cursor.lstat().st_mode
        if not stat.S_ISDIR(mode):
            raise ConfigError("Unsafe directory component")
    return path.resolve(strict=True)


def verify_physical_isolation(active):
    """Read-only snapshot check; not authorization to register or deploy."""
    prepare_candidate(active)
    targets, projects = parse_config(active)
    try:
        root = _physical_directory(ROOT)
        lab_paths = [root, _physical_directory(ROOT / "deployments"),
                     _physical_directory(ROOT / "runtime")]
        for path in (ROOT / "deployments" / LAB_ID, ROOT / "runtime" / LAB_ID):
            try:
                path.lstat()
            except FileNotFoundError:
                continue
            raise ConfigError("Lab destination already exists")
        existing = [path for t in targets.values()
                    for path in (t.deployment_root, t.runtime_root)]
        existing += [path for p in projects.values()
                     for path in (p.deployment_path, p.runtime_path)]
        for path in existing:
            resolved = _physical_directory(path)
            if any(_overlap(lab, resolved) for lab in lab_paths):
                raise ConfigError("Physical directory overlap")
        return {"verified": True, "registered": False, "deployable": False}
    except (OSError, RuntimeError) as exc:
        raise ConfigError("Physical isolation cannot be verified") from exc


def prepare_registration_preview(active):
    """Prepare an inert preview only after both checks; never write configuration."""
    candidate = prepare_candidate(active)
    verify_physical_isolation(active)
    return {**candidate, "physical_isolation": "verified",
            "registration_enabled": False, "requires_explicit_authorization": True}
