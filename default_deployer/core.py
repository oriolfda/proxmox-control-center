"""Fail-closed, read-only planning baseline for the PCC Default Deployer."""
from dataclasses import dataclass
from pathlib import Path
import json
import re

ID = re.compile(r"[a-z][a-z0-9-]{0,62}\Z")
SHA = re.compile(r"[0-9a-f]{40}\Z")
REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,127}\Z")

class ConfigError(ValueError):
    pass

def identifier(value, field):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ConfigError("Invalid " + field)
    return value

def absolute(value, field):
    if not isinstance(value, str) or not value.startswith("/"):
        raise ConfigError("Invalid " + field)
    p = Path(value)
    if ".." in p.parts or str(p) == "/":
        raise ConfigError("Unsafe " + field)
    return p

def filename(value, field):
    if not isinstance(value, str) or not value or "/" in value or "\\" in value or value in (".", ".."):
        raise ConfigError("Invalid " + field)
    return value

@dataclass(frozen=True)
class Target:
    id: str
    environment: str
    deployment_root: Path
    runtime_root: Path

@dataclass(frozen=True)
class Project:
    id: str
    target_id: str
    repository: str
    branch: str
    deployment_path: Path
    compose_file: str
    runtime_path: Path
    env_file: str
    persistence: tuple[str, ...]

def parse_config(raw):
    if not isinstance(raw, dict) or set(raw) != {"schema_version", "targets", "projects"} or raw["schema_version"] != 1:
        raise ConfigError("Unsupported schema")
    if not isinstance(raw["targets"], list) or not isinstance(raw["projects"], list):
        raise ConfigError("Targets and projects must be arrays")
    targets = {}
    for t in raw["targets"]:
        if not isinstance(t, dict) or set(t) != {"id", "environment", "deployment_root", "runtime_root"}:
            raise ConfigError("Invalid target fields")
        tid = identifier(t["id"], "target id")
        if tid in targets:
            raise ConfigError("Duplicate target")
        targets[tid] = Target(tid, identifier(t["environment"], "environment"),
                              absolute(t["deployment_root"], "deployment root"),
                              absolute(t["runtime_root"], "runtime root"))
    projects = {}
    for p in raw["projects"]:
        expected = {"id", "target_id", "repository", "branch", "deployment_path", "compose_file", "runtime_path", "env_file", "persistence"}
        if not isinstance(p, dict) or set(p) != expected:
            raise ConfigError("Invalid project fields")
        pid, tid = identifier(p["id"], "project id"), identifier(p["target_id"], "target id")
        if tid not in targets or (pid, tid) in projects:
            raise ConfigError("Unknown target or duplicate binding")
        repo, branch = p["repository"], p["branch"]
        if not isinstance(repo, str) or not repo.startswith(("https://", "ssh://git@")) or any(c.isspace() for c in repo) or len(repo) > 2048:
            raise ConfigError("Repository must be HTTPS or SSH")
        if not isinstance(branch, str) or not REF.fullmatch(branch) or ".." in branch or "//" in branch or branch.endswith(("/", ".", ".lock")):
            raise ConfigError("Invalid branch")
        deploy, runtime = absolute(p["deployment_path"], "deployment path"), absolute(p["runtime_path"], "runtime path")
        target = targets[tid]
        if target.deployment_root not in deploy.parents or target.runtime_root not in runtime.parents:
            raise ConfigError("Paths outside authorized roots")
        persistence = p["persistence"]
        if not isinstance(persistence, list) or any(not isinstance(x, str) for x in persistence) or len(set(persistence)) != len(persistence):
            raise ConfigError("Invalid persistence")
        for item in persistence:
            filename(item, "persistence")
        projects[pid, tid] = Project(pid, tid, repo, branch, deploy,
                                      filename(p["compose_file"], "compose file"), runtime,
                                      filename(p["env_file"], "env file"), tuple(persistence))
    paths = [p.deployment_path for p in projects.values()]
    if len(paths) != len(set(paths)):
        raise ConfigError("Deployment path shared by projects")
    return targets, projects

def load_config(path):
    with open(path, encoding="utf-8") as stream:
        return parse_config(json.load(stream))

def plan(config_path, project_id, target_id, expected_commit):
    identifier(project_id, "project id")
    identifier(target_id, "target id")
    if not isinstance(expected_commit, str) or not SHA.fullmatch(expected_commit):
        raise ConfigError("Exact 40-character commit SHA required")
    _, projects = load_config(config_path)
    project = projects.get((project_id, target_id))
    if project is None:
        raise ConfigError("Unauthorized project/target binding")
    return {"schema_version": 1, "project_id": project.id, "target_id": project.target_id,
            "repository": project.repository, "branch": project.branch,
            "expected_commit": expected_commit, "deployment_path": str(project.deployment_path),
            "compose_file": project.compose_file, "persistence": list(project.persistence),
            "execution_available": False, "state": "planned"}
