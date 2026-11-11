"""Conservative read-only composition of journal, path manifest and filesystem.

Individual inspections take their own binding locks. This snapshot is not
atomic across the three sources and must never authorize a mutation.
"""
from .recovery import inspect_recovery_plan, RecoveryError
from .operation_paths import inspect_operation_paths
from .filesystem_inspection import inspect_recovery_filesystem, InspectionError
from .core import ConfigError


def inspect_recovery_evidence(state_root, project_id, target_id, persistence):
    """Return correlated evidence or a fail-closed manual inspection requirement."""
    plan = inspect_recovery_plan(state_root, project_id, target_id)
    result = {"plan": plan, "manifest": None, "filesystem": None,
              "requires_manual_recovery": plan["requires_manual_recovery"],
              "automatic_actions_allowed": False,
              "evidence_complete": False, "consistent_snapshot": False}
    if not plan["requires_manual_recovery"]:
        return result
    manifest = inspect_operation_paths(state_root, project_id, target_id,
                                       plan["operation_id"])
    result["manifest"] = manifest
    if not manifest["manifest_present"]:
        result["reason"] = "missing_operation_manifest"
        return result
    try:
        evidence = inspect_recovery_filesystem(
            manifest["destination"], manifest["stage"], manifest["backup"], persistence)
    except (InspectionError, ConfigError) as exc:
        result["reason"] = "unsafe_or_unreadable_filesystem"
        result["inspection_error"] = str(exc)
        return result
    result["filesystem"] = evidence
    if not evidence["destination"]["exists"]:
        result["reason"] = "destination_missing"
    elif not all(evidence["persistence_present"].values()):
        result["reason"] = "persistence_missing"
    else:
        result["reason"] = "manual_runtime_and_content_verification_required"
    # The journal, manifest and filesystem are sampled separately; even
    # successful reads cannot establish atomicity or verified runtime health.
    return result
