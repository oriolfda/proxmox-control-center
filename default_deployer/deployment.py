"""Read-only deployment preflight. No Docker or filesystem mutations."""
import json
from pathlib import Path
import subprocess
from .core import ConfigError, SHA, identifier, load_config

class DeploymentError(RuntimeError):
    pass

def preflight(config_path, state_root, project_id, target_id, expected_commit):
    """Check that a prepared source is eligible for deployment, without deploying."""
    identifier(project_id, "project id")
    identifier(target_id, "target id")
    if not isinstance(expected_commit, str) or not SHA.fullmatch(expected_commit):
        raise ConfigError("Exact commit SHA required")
    _, projects = load_config(config_path)
    project = projects.get((project_id, target_id))
    if project is None:
        raise ConfigError("Unauthorized project/target binding")
    root = Path(state_root)
    if not root.is_absolute() or ".." in root.parts or root == Path("/") or root.is_symlink():
        raise ConfigError("Unsafe state root")
    source = root / (project_id + "--" + target_id + ".source")
    record = root / (project_id + "--" + target_id + ".prepared.json")
    if source.is_symlink() or record.is_symlink() or not source.is_dir() or not record.is_file():
        raise DeploymentError("Prepared source unavailable or unsafe")
    try:
        prepared = json.loads(record.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        raise DeploymentError("Invalid preparation record") from exc
    if not isinstance(prepared, dict) or any(prepared.get(k) != v for k, v in {
        "project_id": project_id, "target_id": target_id,
        "prepared_commit": expected_commit, "repository": project.repository,
        "branch": project.branch}.items()):
        raise DeploymentError("Preparation does not match authorized binding and SHA")
    try:
        checked = subprocess.run(
            ["git", "-C", str(source), "rev-parse", "HEAD"], check=True,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
            timeout=15).stdout.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        raise DeploymentError("Prepared Git source cannot be verified") from exc
    if checked != expected_commit:
        raise DeploymentError("Prepared checkout SHA mismatch")
    compose = source / project.compose_file
    if compose.is_symlink() or not compose.is_file():
        raise DeploymentError("Compose file absent or unsafe")
    runtime_env = project.runtime_path / project.env_file
    if runtime_env.is_symlink() or not runtime_env.is_file():
        raise DeploymentError("Runtime environment file unavailable")
    if project.deployment_path.is_symlink() or project.runtime_path.is_symlink():
        raise DeploymentError("Unsafe deployment/runtime directory")
    return {"state": "ready", "project_id": project_id, "target_id": target_id,
            "commit": expected_commit, "compose_file": project.compose_file,
            "deployment_path": str(project.deployment_path),
            "execution_available": False}
