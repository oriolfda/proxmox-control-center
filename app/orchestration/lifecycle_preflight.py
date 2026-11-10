"""Read-only, fail-closed lifecycle preflight for existing orchestrators.

No network, filesystem, credentials, or execution. Caller must provide an
authenticated and validated observation; this module does not authenticate it.
"""
from dataclasses import dataclass
import re

from app.orchestration.component_manifest import ComponentManifest

_SHA = re.compile(r"^[0-9a-f]{40}$")
_VERSION = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z0-9.-]+)?$")


@dataclass(frozen=True)
class InstanceObservation:
    instance_id: str
    component_id: str
    version: str | None
    source_commit: str | None
    protocol_version: str | None
    health: str
    authenticated: bool
    runtime_verified: bool
    backup_verified: bool


@dataclass(frozen=True)
class PreflightResult:
    instance_id: str
    component_id: str
    observed_version: str | None
    target_version: str
    eligible_for_adoption: bool
    eligible_for_upgrade: bool
    blockers: tuple[str, ...]
    execution_authorized: bool = False


def assess_instance(manifest: ComponentManifest, observation: InstanceObservation) -> PreflightResult:
    if not isinstance(manifest, ComponentManifest) or not isinstance(observation, InstanceObservation):
        raise TypeError("Validated manifest and observation required")
    blockers = []
    if observation.component_id != manifest.component_id:
        blockers.append("component_identity_mismatch")
    if not observation.authenticated:
        blockers.append("identity_not_authenticated")
    if observation.health != "healthy":
        blockers.append("health_not_verified")
    if observation.protocol_version != "1.0":
        blockers.append("protocol_not_compatible")
    if not observation.runtime_verified:
        blockers.append("runtime_not_verified")
    if not isinstance(observation.version, str) or not _VERSION.fullmatch(observation.version):
        blockers.append("installed_version_unknown")
    if not isinstance(observation.source_commit, str) or not _SHA.fullmatch(observation.source_commit):
        blockers.append("installed_commit_unknown")
    adoption = not blockers and "adopt" in manifest.operations
    upgrade_blockers = list(blockers)
    if not observation.backup_verified:
        upgrade_blockers.append("backup_not_verified")
    if observation.source_commit == manifest.source_commit:
        upgrade_blockers.append("already_at_target_commit")
    if "upgrade" not in manifest.operations:
        upgrade_blockers.append("upgrade_not_declared")
    return PreflightResult(
        instance_id=observation.instance_id,
        component_id=observation.component_id,
        observed_version=observation.version,
        target_version=manifest.version,
        eligible_for_adoption=adoption,
        eligible_for_upgrade=not upgrade_blockers,
        blockers=tuple(dict.fromkeys(blockers + upgrade_blockers)),
    )
