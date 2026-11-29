"""Explicit, fail-closed Git preparation by exact SHA.

No Docker execution, secret management or automatic deployment.
"""
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from .core import ConfigError, load_config, identifier, SHA
from .safety import safe_state_root, binding_lock

class PreparationError(RuntimeError):
    pass

def _safe_root(root):
    root = Path(root)
    if not root.is_absolute() or ".." in root.parts or root == Path("/"):
        raise ConfigError("Unsafe state root")
    if root.is_symlink():
        raise ConfigError("State root must not be a symlink")
    return root

def _run_git(*args, cwd=None, repository=None, target_id=None):
    # No shell, no embedded credentials, no arbitrary command strings.
    # Credentials must be provisioned outside this process.
    from .git_credentials import git_session
    from contextlib import nullcontext
    with (git_session(repository,target_id=target_id) if repository else nullcontext(dict(os.environ))) as env:
        env["GIT_TERMINAL_PROMPT"] = "0"
        env["GIT_CONFIG_NOSYSTEM"] = "1"
        env["GIT_OPTIONAL_LOCKS"] = "0"
        result = subprocess.run(["git", *args], cwd=cwd, env=env,
                                text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, timeout=180, check=False)
    if result.returncode:
        raise PreparationError("Git operation failed (details suppressed)")
    return result.stdout.strip()

def prepare(config_path, state_root, project_id, target_id, expected_commit,
            *, execute=False):
    """Prepare a verified source snapshot; requires explicit execution opt-in.

    Per-binding advisory lock serializes preparations, but the future deploy
    implementation must acquire the SAME lock across its full transaction.
    """
    identifier(project_id, "project id")
    identifier(target_id, "target id")
    if not isinstance(expected_commit, str) or not SHA.fullmatch(expected_commit):
        raise ConfigError("Exact 40-character commit SHA required")
    _, projects = load_config(config_path)
    project = projects.get((project_id, target_id))
    if project is None:
        raise ConfigError("Unauthorized project/target binding")
    if not execute:
        raise PreparationError("Execution disabled; explicit opt-in required")

    root = safe_state_root(state_root, create=True)
    with binding_lock(root, project_id, target_id):
        destination = root / (project_id + "--" + target_id + ".source")
        record = root / (project_id + "--" + target_id + ".prepared.json")
        if destination.is_symlink() or record.is_symlink():
            raise PreparationError("Unsafe existing state path")
        if destination.exists() and not destination.is_dir():
            raise PreparationError("Invalid source destination")
        staging = Path(tempfile.mkdtemp(prefix=".prepare-", dir=root))
        previous = None
        try:
            _run_git("clone", "--quiet", "--no-checkout", "--single-branch",
                     "--branch", project.branch, "--", project.repository, str(staging), repository=project.repository,target_id=target_id)
            actual = _run_git("-C", str(staging), "rev-parse", "refs/remotes/origin/" + project.branch)
            if actual != expected_commit:
                raise PreparationError("Expected SHA differs from repository branch tip")
            _run_git("-C", str(staging), "checkout", "--detach", expected_commit)
            checked = _run_git("-C", str(staging), "rev-parse", "HEAD")
            if checked != expected_commit:
                raise PreparationError("Checked-out commit mismatch")
            if destination.exists():
                previous = root / (".previous-" + project_id + "--" + target_id)
                if previous.exists() or previous.is_symlink():
                    raise PreparationError("Previous source requires manual recovery")
                destination.rename(previous)
            try:
                staging.rename(destination)
            except Exception:
                if previous is not None:
                    previous.rename(destination)
                    previous = None
                raise
            payload = {"project_id": project_id, "target_id": target_id,
                       "prepared_commit": expected_commit, "repository": project.repository,
                       "branch": project.branch}
            fd, tmp = tempfile.mkstemp(prefix=".state-", dir=root)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as output:
                    json.dump(payload, output, sort_keys=True)
                    output.flush()
                    os.fsync(output.fileno())
                os.replace(tmp, record)
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)
            if previous is not None:
                shutil.rmtree(previous)
            return {"state": "prepared", "project_id": project_id,
                    "target_id": target_id, "commit": expected_commit}
        finally:
            if staging.exists():
                shutil.rmtree(staging)
