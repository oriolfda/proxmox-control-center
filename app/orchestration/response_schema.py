"""Strict untrusted discovery response validation for PCC.

Only validates public read-only metadata. Never authorizes deployment.
"""
import re
from urllib.parse import urlsplit

_ID = re.compile(r"^[a-z][a-z0-9-]{0,62}$")
_SHA = re.compile(r"^[a-zA-Z0-9._/-]{1,128}$")
_ALLOWED_ACTIONS = {"prepare", "deploy", "approve"}
_ALLOWED_STATES = {"queued", "running", "succeeded", "failed", "unknown", "cancelled"}


class ResponseSchemaError(ValueError):
    pass


def _object(value, keys, name):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise ResponseSchemaError("Invalid " + name)
    return value


def _id(value):
    return isinstance(value, str) and bool(_ID.fullmatch(value))


def validate_snapshot(snapshot, expected_id):
    _object(snapshot, ("orchestrator_id", "health", "capabilities", "projects"), "snapshot")
    if not _id(expected_id) or snapshot["orchestrator_id"] != expected_id:
        raise ResponseSchemaError("Orchestrator identity mismatch")
    health = _object(snapshot["health"], (
        "protocol_version", "orchestrator_id", "status", "live_target_verified"
    ), "health")
    if (health["protocol_version"] != "1.0" or health["orchestrator_id"] != expected_id
            or health["status"] != "configuration_valid"
            or type(health["live_target_verified"]) is not bool):
        raise ResponseSchemaError("Invalid health values")
    caps = _object(snapshot["capabilities"], (
        "protocol_version", "orchestrator_id", "adapter_kinds",
        "actions", "operation_states", "features"
    ), "capabilities")
    if caps["protocol_version"] != "1.0" or caps["orchestrator_id"] != expected_id:
        raise ResponseSchemaError("Invalid capabilities identity")
    if caps["adapter_kinds"] != ["ssh"]:
        raise ResponseSchemaError("Unknown adapter kind")
    for name, allowed in (("actions", _ALLOWED_ACTIONS), ("operation_states", _ALLOWED_STATES)):
        values = caps[name]
        if (not isinstance(values, list) or any(not isinstance(v, str) or v not in allowed for v in values)
                or len(values) != len(set(values))):
            raise ResponseSchemaError("Invalid " + name)
    features = _object(caps["features"], (
        "read_only_discovery", "execution_api_available",
        "approval_api_available", "idempotent_operations"
    ), "features")
    if (features["read_only_discovery"] is not True
            or any(features[name] is not False for name in (
                "execution_api_available", "approval_api_available", "idempotent_operations"
            ))):
        raise ResponseSchemaError("Unsupported capabilities")
    projects = _object(snapshot["projects"], ("schema_version", "bindings"), "projects")
    if type(projects["schema_version"]) is not int or projects["schema_version"] != 1:
        raise ResponseSchemaError("Invalid registry version")
    bindings = projects["bindings"]
    if not isinstance(bindings, list) or len(bindings) > 1000:
        raise ResponseSchemaError("Invalid registry size")
    seen = set()
    for binding in bindings:
        _object(binding, (
            "project_id", "environment_id", "target_id",
            "repository_url", "branch", "allowed_actions"
        ), "binding")
        if not all(_id(binding[field]) for field in ("project_id", "environment_id", "target_id")):
            raise ResponseSchemaError("Invalid binding identifier")
        key = (binding["project_id"], binding["environment_id"])
        if key in seen:
            raise ResponseSchemaError("Duplicate binding")
        seen.add(key)
        repo = binding["repository_url"]
        if not isinstance(repo, str) or len(repo) > 2048:
            raise ResponseSchemaError("Invalid repository URL")
        try:
            parsed = urlsplit(repo)
        except ValueError as exc:
            raise ResponseSchemaError("Invalid repository URL") from exc
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
                or parsed.password is not None or parsed.fragment or any(c.isspace() for c in repo)):
            raise ResponseSchemaError("Invalid repository URL")
        branch = binding["branch"]
        if (not isinstance(branch, str) or not _SHA.fullmatch(branch)
                or ".." in branch or "//" in branch or branch.endswith(("/", ".", ".lock"))
                or branch.startswith("-")):
            raise ResponseSchemaError("Invalid branch")
        actions = binding["allowed_actions"]
        if (not isinstance(actions, list) or not actions
                or any(not isinstance(a, str) or a not in _ALLOWED_ACTIONS for a in actions)
                or len(actions) != len(set(actions))):
            raise ResponseSchemaError("Invalid binding actions")
        if not set(actions).issubset(caps["actions"]):
            raise ResponseSchemaError("Binding exceeds advertised actions")
    return snapshot
