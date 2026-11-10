"""Declarative component lifecycle manifest validation.

No installation, remote execution, secret access, or filesystem writes.
A validated manifest is NOT authorization to install or upgrade.
"""
from dataclasses import dataclass
import re

_ID = re.compile(r"^[a-z][a-z0-9-]{0,62}$")
_SHA = re.compile(r"^[0-9a-f]{40}$")
_VERSION = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z0-9.-]+)?$")
_ALLOWED = {"install", "adopt", "upgrade", "rollback"}


class ComponentManifestError(ValueError):
    pass


@dataclass(frozen=True)
class ComponentManifest:
    component_id: str
    version: str
    source_commit: str
    operations: frozenset[str]
    health_path: str
    requires_manual_approval: bool


def parse_component_manifest(raw):
    if not isinstance(raw, dict) or set(raw) != {
        "schema_version", "component", "release", "lifecycle", "health"
    } or type(raw.get("schema_version")) is not int or raw["schema_version"] != 1:
        raise ComponentManifestError("Unsupported component manifest")
    component, release, lifecycle, health = (
        raw["component"], raw["release"], raw["lifecycle"], raw["health"]
    )
    if any(not isinstance(x, dict) for x in (component, release, lifecycle, health)):
        raise ComponentManifestError("Invalid component manifest section")
    if (set(component) != {"id", "kind"}
            or not isinstance(component["id"], str) or not _ID.fullmatch(component["id"])
            or component["kind"] != "orchestrator"):
        raise ComponentManifestError("Invalid component identity")
    if (set(release) != {"version", "source_commit"}
            or not isinstance(release["version"], str)
            or not _VERSION.fullmatch(release["version"])
            or not isinstance(release["source_commit"], str)
            or not _SHA.fullmatch(release["source_commit"])):
        raise ComponentManifestError("Release must be versioned and commit-pinned")
    if (set(lifecycle) != {"operations", "requires_manual_approval"}
            or not isinstance(lifecycle["operations"], list)
            or not lifecycle["operations"]
            or any(not isinstance(op, str) or op not in _ALLOWED
                   for op in lifecycle["operations"])
            or len(set(lifecycle["operations"])) != len(lifecycle["operations"])
            or lifecycle["requires_manual_approval"] is not True):
        raise ComponentManifestError("Unsafe lifecycle policy")
    if (set(health) != {"path"} or not isinstance(health["path"], str)
            or health["path"] != "/v1/health"):
        raise ComponentManifestError("Unsupported health check")
    return ComponentManifest(
        component_id=component["id"],
        version=release["version"],
        source_commit=release["source_commit"],
        operations=frozenset(lifecycle["operations"]),
        health_path=health["path"],
        requires_manual_approval=True,
    )
