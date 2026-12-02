"""Public, read-only lifecycle readiness projection for PCC Settings.

The legacy Projects provider is NOT a native-v1 instance and its successful
project inventory check does not establish install/runtime/version identity.
No network, secret access, or mutation takes place here.
"""

def public_lifecycle_readiness(item):
    if item.get("integrated") is True:
        return {"management_mode": "integrated", "adoption": "not_applicable",
                "upgrade": "with_pcc", "blockers": [], "actions_available": [],
                "execution_authorized": False}
    kind = item.get("adapter_kind")
    if kind == "existing-projects":
        return {
            "management_mode": "existing_provider",
            "adoption": "blocked",
            "upgrade": "blocked",
            "blockers": [
                "native_protocol_not_verified",
                "runtime_identity_not_verified",
                "installed_version_unknown",
                "installed_commit_unknown",
                "backup_not_verified",
            ],
            "actions_available": [],
            "execution_authorized": False,
        }
    if kind == "native-v1":
        blockers = ["discovery_not_verified", "runtime_identity_not_verified",
                    "installed_version_unknown", "installed_commit_unknown",
                    "backup_not_verified"]
        if not item.get("enabled"):
            blockers.insert(0, "registration_disabled")
        return {
            "management_mode": "registered_native",
            "adoption": "blocked",
            "upgrade": "blocked",
            "blockers": blockers,
            "actions_available": [],
            "execution_authorized": False,
        }
    return {
        "management_mode": "unsupported",
        "adoption": "blocked",
        "upgrade": "blocked",
        "blockers": ["unsupported_adapter"],
        "actions_available": [],
        "execution_authorized": False,
    }
