"""Offline candidate only: no writes, network, Docker or active registration."""
from copy import deepcopy
from pathlib import Path
import stat
import os
import re

from default_deployer.core import ConfigError, parse_config

LAB_ID = "test-qa-suite-default-lab"
TARGET_ID = "test-qa"
ROOT = Path("/srv/pcc-disposable-lab")
REPOSITORY = "https://forgejo.example.invalid/Uriester/qa-suite-default-lab.git"


def _overlap(a, b):
    return a == b or a in b.parents or b in a.parents


def prepare_candidate(active, *, sandbox_root=None):
    """Return an inert candidate, refusing collisions with existing bindings."""
    root = ROOT if sandbox_root is None else Path(sandbox_root)
    targets, projects = parse_config(active)
    if TARGET_ID in targets or any(p.id == LAB_ID for p in projects.values()):
        raise ConfigError("Lab identity already exists")
    for target in targets.values():
        for path in (target.deployment_root, target.runtime_root):
            if _overlap(root, path):
                raise ConfigError("Lab root overlaps an existing target")
    for project in projects.values():
        for path in (project.deployment_path, project.runtime_path):
            if _overlap(root, path):
                raise ConfigError("Lab root overlaps an existing project")
    candidate = deepcopy(active)
    candidate["targets"].append({
        "id": TARGET_ID, "environment": "test",
        "deployment_root": str(root / "deployments"),
        "runtime_root": str(root / "runtime"),
    })
    candidate["projects"].append({
        "id": LAB_ID, "target_id": TARGET_ID, "repository": REPOSITORY,
        "branch": "qa", "deployment_path": str(root / "deployments" / LAB_ID),
        "runtime_path": str(root / "runtime" / LAB_ID),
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


def _mount_points():
    """Read Linux mount namespace, including same-device bind mounts."""
    points = []
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        fields = line.split(" - ", 1)
        if len(fields) != 2 or len(fields[0].split()) < 6:
            raise ConfigError("Invalid mount information")
        value = fields[0].split()[4]
        value = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), value)
        if not value.startswith("/"):
            raise ConfigError("Invalid mount point")
        points.append(Path(value))
    if not points:
        raise ConfigError("Mount information unavailable")
    return points


def _check_sandbox_security(root, lab_paths):
    for point in _mount_points():
        if point == root or root in point.parents:
            raise ConfigError("Mount inside sandbox")
    for path in lab_paths:
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid():
            raise ConfigError("Sandbox owner or type is unsafe")
        if info.st_mode & 0o022:
            raise ConfigError("Sandbox writable by group or others")
    for parent in root.parents:
        info = parent.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid not in (0, os.geteuid()):
            raise ConfigError("Unsafe sandbox ancestor")
        if info.st_mode & 0o022:
            # A root-owned sticky temporary directory is acceptable for CI
            # and cannot permit other users to replace an owned child.
            if not (info.st_uid == 0 and info.st_mode & stat.S_ISVTX):
                raise ConfigError("Writable sandbox ancestor")


def verify_physical_isolation(active, *, sandbox_root=None):
    """Read-only snapshot check; not authorization to register or deploy."""
    prepare_candidate(active, sandbox_root=sandbox_root)
    targets, projects = parse_config(active)
    try:
        root = _physical_directory(ROOT if sandbox_root is None else Path(sandbox_root))
        lab_paths = [root, _physical_directory(root / "deployments"),
                     _physical_directory(root / "runtime")]
        _check_sandbox_security(root, lab_paths)
        for path in (root / "deployments" / LAB_ID, root / "runtime" / LAB_ID):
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


def prepare_registration_preview(active, *, sandbox_root=None):
    """Prepare an inert preview only after both checks; never write configuration."""
    candidate = prepare_candidate(active, sandbox_root=sandbox_root)
    verify_physical_isolation(active, sandbox_root=sandbox_root)
    return {**candidate, "physical_isolation": "verified",
            "registration_enabled": False, "requires_explicit_authorization": True}
