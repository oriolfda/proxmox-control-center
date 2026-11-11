"""Non-destructive Compose verification under the shared deployment lock."""
import os
from pathlib import Path
import subprocess
from .core import ConfigError, SHA, identifier, load_config
from .deployment import DeploymentError, preflight
from .safety import safe_state_root, binding_lock

def check_compose(config_path, state_root, project_id, target_id, expected_commit):
    identifier(project_id, "project id")
    identifier(target_id, "target id")
    if not isinstance(expected_commit, str) or not SHA.fullmatch(expected_commit):
        raise ConfigError("Exact commit SHA required")
    _, projects = load_config(config_path)
    project = projects.get((project_id, target_id))
    if project is None:
        raise ConfigError("Unauthorized binding")
    root = safe_state_root(state_root)
    with binding_lock(root, project_id, target_id):
        result = preflight(config_path, root, project_id, target_id, expected_commit)
        source = root / (project_id + "--" + target_id + ".source")
        # Config validation only; no Docker build, up, down or volume operations.
        env = dict(os.environ)
        env["COMPOSE_DISABLE_ENV_FILE"] = "1"
        env["COMPOSE_INTERACTIVE_NO_CLI"] = "1"
        try:
            completed = subprocess.run(
                ["docker", "compose", "--project-directory", str(source),
                 "-f", str(source / project.compose_file), "--env-file",
                 str(project.runtime_path / project.env_file),
                 "-p", project.id, "config", "--quiet"],
                cwd=source, env=env, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, check=False, timeout=45)
        except (OSError, subprocess.SubprocessError) as exc:
            raise DeploymentError("Compose validation unavailable") from exc
        if completed.returncode != 0:
            raise DeploymentError("Compose validation failed")
        return {**result, "compose_valid": True, "execution_available": False}
