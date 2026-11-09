"""Strict PCC-native registry parsing. No I/O, credential resolution or network."""
from dataclasses import dataclass
from urllib.parse import urlsplit
import ipaddress
import re

from app.credential_store import parse_secret_ref, InvalidSecretRefError

_ID = re.compile(r"^[a-z][a-z0-9-]{0,62}$")


class OrchestratorRegistryError(ValueError):
    pass


@dataclass(frozen=True)
class RegisteredOrchestrator:
    id: str
    endpoint: str
    credential_ref: str
    enabled: bool
    adapter_kind: str = "native-v1"


@dataclass(frozen=True)
class OrchestratorRegistry:
    entries: tuple[RegisteredOrchestrator, ...]

    def public_inventory(self):
        return [
            {"id": item.id, "endpoint": item.endpoint,
             "adapter_kind": item.adapter_kind, "enabled": item.enabled,
             "status": "not_checked" if item.enabled else "disabled",
             "actions_available": []}
            for item in self.entries
        ]


def parse_registry(raw):
    if (not isinstance(raw, dict) or set(raw) != {"schema_version", "orchestrators"}
            or type(raw["schema_version"]) is not int or raw["schema_version"] != 1
            or not isinstance(raw["orchestrators"], list) or len(raw["orchestrators"]) > 100):
        raise OrchestratorRegistryError("Invalid registry")
    entries, seen = [], set()
    for row in raw["orchestrators"]:
        if not isinstance(row, dict) or set(row) != {
            "id", "adapter_kind", "endpoint", "credential_ref", "enabled"
        }:
            raise OrchestratorRegistryError("Invalid entry")
        oid = row["id"]
        if not isinstance(oid, str) or not _ID.fullmatch(oid) or oid in seen:
            raise OrchestratorRegistryError("Invalid or duplicate identity")
        seen.add(oid)
        if row["adapter_kind"] != "native-v1" or type(row["enabled"]) is not bool:
            raise OrchestratorRegistryError("Unsupported adapter")
        endpoint = row["endpoint"]
        if not isinstance(endpoint, str):
            raise OrchestratorRegistryError("Invalid endpoint")
        try:
            parsed = urlsplit(endpoint)
            port = parsed.port
            host = parsed.hostname
        except ValueError as exc:
            raise OrchestratorRegistryError("Invalid endpoint") from exc
        if (parsed.scheme != "https" or not host or not port
                or parsed.username is not None or parsed.password is not None
                or parsed.path not in ("", "/") or parsed.query or parsed.fragment
                or any(c.isspace() for c in endpoint)):
            raise OrchestratorRegistryError("Expected HTTPS origin with explicit port")
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]{0,252}", host):
                raise OrchestratorRegistryError("Invalid hostname")
        else:
            if ip.is_unspecified or ip.is_multicast or ip.is_loopback:
                raise OrchestratorRegistryError("Unsupported endpoint address")
        ref = row["credential_ref"]
        try:
            parsed_ref = parse_secret_ref(ref)
        except InvalidSecretRefError as exc:
            raise OrchestratorRegistryError("Invalid credential reference") from exc
        if parsed_ref.provider != "orchestrator":
            raise OrchestratorRegistryError("Wrong credential provider")
        entries.append(RegisteredOrchestrator(
            id=oid, endpoint=endpoint.rstrip("/"),
            credential_ref=parsed_ref.ref, enabled=row["enabled"],
        ))
    return OrchestratorRegistry(tuple(entries))
