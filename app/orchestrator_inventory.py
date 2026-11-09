"""Read-only orchestrator inventory for PCC Settings.

This initial integration intentionally does not contact O01, resolve credentials,
write configuration or enable orchestrator actions.
"""
import json
import os
import re
from urllib.parse import urlsplit

DEFAULT_REGISTRY_PATH = "/app/data/orchestrators/registry.json"
_ID = re.compile(r"^[a-z][a-z0-9-]{0,62}$")
_REF = re.compile(r"^credential:orchestrator/[a-z0-9][a-z0-9_.-]*$")


def read_inventory(path=None):
    """Return public data only. Invalid or unreadable registry fails closed."""
    path = path or os.environ.get("PCC_ORCHESTRATOR_REGISTRY_FILE", DEFAULT_REGISTRY_PATH)
    empty = {"schema_version": 1, "read_only": True, "items": [], "status": "not_configured"}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            raw = json.load(handle)
    except FileNotFoundError:
        return empty
    except (OSError, ValueError, UnicodeError):
        return dict(empty, status="invalid_configuration")
    try:
        if (not isinstance(raw, dict) or set(raw) != {"schema_version", "orchestrators"}
                or type(raw["schema_version"]) is not int or raw["schema_version"] != 1
                or not isinstance(raw["orchestrators"], list)
                or len(raw["orchestrators"]) > 100):
            raise ValueError("Invalid registry")
        items = []
        seen = set()
        for row in raw["orchestrators"]:
            if not isinstance(row, dict) or set(row) != {
                "id", "adapter_kind", "endpoint", "credential_ref", "enabled"
            }:
                raise ValueError("Invalid entry")
            oid = row["id"]
            if not isinstance(oid, str) or not _ID.fullmatch(oid) or oid in seen:
                raise ValueError("Invalid identity")
            seen.add(oid)
            if row["adapter_kind"] != "native-v1" or type(row["enabled"]) is not bool:
                raise ValueError("Unsupported entry")
            if not isinstance(row["credential_ref"], str) or not _REF.fullmatch(row["credential_ref"]):
                raise ValueError("Invalid credential reference")
            endpoint = row["endpoint"]
            if not isinstance(endpoint, str):
                raise ValueError("Invalid endpoint")
            url = urlsplit(endpoint)
            if (url.scheme != "https" or not url.hostname or url.port is None
                    or url.username is not None or url.password is not None
                    or url.path not in ("", "/") or url.query or url.fragment):
                raise ValueError("Invalid HTTPS origin")
            items.append({
                "id": oid, "adapter_kind": "native-v1",
                "endpoint": endpoint, "enabled": row["enabled"],
                "status": "not_checked" if row["enabled"] else "disabled",
                "actions_available": [],
            })
        return {"schema_version": 1, "read_only": True,
                "items": sorted(items, key=lambda row: row["id"]), "status": "configured"}
    except (TypeError, ValueError, KeyError):
        return dict(empty, status="invalid_configuration")
