from dataclasses import dataclass, field
from typing import Any


POLICY_MANAGED = "managed"
POLICY_LIMITED = "limited"
POLICY_READONLY = "readonly"
VALID_HOST_POLICIES = frozenset({
    POLICY_MANAGED,
    POLICY_LIMITED,
    POLICY_READONLY,
})


@dataclass(frozen=True)
class HostPolicy:
    mode: str
    reason: str | None = None
    allowed_operations: tuple[str, ...] = ()

    def __post_init__(self):
        mode = str(self.mode or "").strip().lower()
        if mode not in VALID_HOST_POLICIES:
            raise ValueError(f"Unknown host policy: {self.mode}")

        object.__setattr__(self, "mode", mode)
        object.__setattr__(
            self,
            "allowed_operations",
            tuple(
                str(value).strip()
                for value in self.allowed_operations
                if str(value).strip()
            ),
        )

    @property
    def install_placement_allowed(self):
        return self.mode == POLICY_MANAGED

    @property
    def protected(self):
        return self.mode != POLICY_MANAGED

    def to_dict(self):
        data = {"mode": self.mode}
        if self.reason:
            data["reason"] = self.reason
        if self.allowed_operations:
            data["allowed_operations"] = list(self.allowed_operations)
        return data


@dataclass(frozen=True)
class SiteHost:
    id: str
    provider: str
    host_type: str
    display_name: str
    vmid: int | None = None
    addresses: tuple[str, ...] = ()
    endpoints: dict[str, Any] = field(default_factory=dict)
    role: str | None = None
    labels: tuple[str, ...] = ()
    storage_roots: dict[str, str] = field(default_factory=dict)
    capabilities: tuple[str, ...] = ()
    preferred_categories: tuple[str, ...] = ()
    policy: HostPolicy = field(
        default_factory=lambda: HostPolicy(POLICY_READONLY)
    )
    credential_refs: dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        host_id = str(self.id or "").strip()
        if not host_id:
            raise ValueError("Site host id is required.")

        provider = str(self.provider or "").strip()
        if not provider:
            raise ValueError(f"Site host provider is required: {host_id}")

        host_type = str(self.host_type or "").strip()
        if not host_type:
            raise ValueError(f"Site host type is required: {host_id}")

        display_name = str(self.display_name or "").strip()
        if not display_name:
            raise ValueError(f"Site host display name is required: {host_id}")

        object.__setattr__(self, "id", host_id)
        object.__setattr__(self, "provider", provider)
        object.__setattr__(self, "host_type", host_type)
        object.__setattr__(self, "display_name", display_name)
        object.__setattr__(
            self,
            "addresses",
            tuple(
                str(value).strip()
                for value in self.addresses
                if str(value).strip()
            ),
        )
        object.__setattr__(
            self,
            "labels",
            tuple(
                str(value).strip()
                for value in self.labels
                if str(value).strip()
            ),
        )
        object.__setattr__(
            self,
            "capabilities",
            tuple(
                sorted({
                    str(value).strip()
                    for value in self.capabilities
                    if str(value).strip()
                })
            ),
        )
        object.__setattr__(
            self,
            "preferred_categories",
            tuple(
                sorted({
                    str(value).strip()
                    for value in self.preferred_categories
                    if str(value).strip()
                })
            ),
        )

    @property
    def primary_address(self):
        return self.addresses[0] if self.addresses else None

    @property
    def managed_storage_root(self):
        return self.storage_roots.get("managed_apps")

    @property
    def install_placement_allowed(self):
        return self.policy.install_placement_allowed

    def to_dict(self):
        data = {
            "id": self.id,
            "provider": self.provider,
            "type": self.host_type,
            "display_name": self.display_name,
            "addresses": list(self.addresses),
            "endpoints": dict(self.endpoints),
            "labels": list(self.labels),
            "storage_roots": dict(self.storage_roots),
            "capabilities": list(self.capabilities),
            "preferred_categories": list(self.preferred_categories),
            "policy": self.policy.to_dict(),
            "credential_refs": dict(self.credential_refs),
        }

        if self.vmid is not None:
            data["vmid"] = self.vmid

        if self.role:
            data["role"] = self.role

        return data

    def to_legacy_docker_host(self):
        if self.vmid is None:
            raise ValueError(
                f"Docker host {self.id} has no VMID/CTID for legacy APIs."
            )

        return {
            "id": self.id,
            "ct": int(self.vmid),
            "vmid": int(self.vmid),
            "name": self.display_name,
            "ip": self.primary_address,
            "role": self.role or self.display_name,
            "managed_storage_root": self.managed_storage_root,
            "capabilities": list(self.capabilities),
            "preferred_categories": list(self.preferred_categories),
            "policy": self.policy.mode,
            "protected": self.policy.protected,
            "protected_reason": self.policy.reason,
            "credential_refs": dict(self.credential_refs),
        }


@dataclass(frozen=True)
class SiteConfig:
    site_id: str
    hosts: tuple[SiteHost, ...]
    providers: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        site_id = str(self.site_id or "").strip()
        if not site_id:
            raise ValueError("Site id is required.")

        ids = [host.id for host in self.hosts]
        if len(ids) != len(set(ids)):
            raise ValueError("Site host ids must be unique.")

        object.__setattr__(self, "site_id", site_id)

    def hosts_by_provider(self, provider):
        provider = str(provider or "").strip()
        return [
            host
            for host in self.hosts
            if host.provider == provider
        ]

    def install_placement_hosts(self, provider=None):
        hosts = (
            self.hosts_by_provider(provider)
            if provider
            else list(self.hosts)
        )
        return [
            host
            for host in hosts
            if host.install_placement_allowed
        ]

    def legacy_docker_hosts(self):
        return [
            host.to_legacy_docker_host()
            for host in self.hosts_by_provider("docker")
        ]

    def provider_config(self, provider):
        return dict(self.providers.get(provider) or {})

    def to_dict(self):
        return {
            "site_id": self.site_id,
            "providers": dict(self.providers),
            "hosts": [host.to_dict() for host in self.hosts],
            "metadata": dict(self.metadata),
        }


def uriester_bootstrap_site_config():
    """Compatibility bootstrap for the current URIester baseline topology."""

    docker_credential_ref = "credential:ssh/controlcenter"
    proxmox_network_ssh_credential_ref = "credential:ssh/proxmox-network"

    return SiteConfig(
        site_id="uriester-bootstrap",
        metadata={
            "purpose": "migration-compatibility-bootstrap",
            "baseline": "URIester Control Center",
        },
        providers={
            "proxmox": {
                "endpoint_env": "PVE_URL",
                "credential_ref": "credential:proxmox/api-token",
                "default_node": "proxmox",
                "network_ssh": {
                    "host": "192.168.0.200",
                    "user": "root",
                    "credential_ref": proxmox_network_ssh_credential_ref,
                },
            },
            "docker": {
                "ssh_user": "controlcenter",
                "ssh_key_path": "/root/.ssh/controlcenter_ed25519",
                "credential_ref": docker_credential_ref,
            },
            "truenas": {
                "host": "192.168.0.210",
                "ssh_user": "truenas_admin",
                "credential_ref": "credential:ssh/truenas-admin",
            },
            "npm": {
                "sqlite_path": "/npm/database.sqlite",
                "source_path": "/opt/infra/npm/data/database.sqlite",
                "proxy_resolve_ip": "192.168.0.215",
            },
            "network": {
                "management_interface": "nic2",
                "wifi_interface": "wlp12s0",
            },
        },
        hosts=(
            SiteHost(
                id="uriester-docker-infra",
                provider="docker",
                host_type="lxc",
                display_name="infra",
                vmid=110,
                addresses=("192.168.0.215",),
                role="infra",
                capabilities=(
                    "docker",
                    "nesting",
                    "tun",
                    "docker_net_admin",
                    "docker_net_raw",
                ),
                preferred_categories=(
                    "networking",
                    "monitoring",
                    "security",
                    "authentication",
                    "management",
                ),
                policy=HostPolicy(POLICY_MANAGED),
                credential_refs={"ssh": docker_credential_ref},
            ),
            SiteHost(
                id="uriester-docker-webapps",
                provider="docker",
                host_type="lxc",
                display_name="webapps",
                vmid=111,
                addresses=("192.168.0.216",),
                role="webapps",
                storage_roots={
                    "managed_apps": "/apps/uriester-managed",
                },
                capabilities=("docker", "nesting"),
                preferred_categories=(
                    "productivity",
                    "development",
                    "financial",
                    "health",
                    "fitness",
                    "utilities",
                ),
                policy=HostPolicy(POLICY_MANAGED),
                credential_refs={"ssh": docker_credential_ref},
            ),
            SiteHost(
                id="uriester-docker-media",
                provider="docker",
                host_type="lxc",
                display_name="media",
                vmid=112,
                addresses=("192.168.0.217",),
                role="media",
                storage_roots={
                    "managed_apps": "/mnt/nvme2-apps",
                },
                capabilities=("docker", "nesting"),
                preferred_categories=("media",),
                policy=HostPolicy(POLICY_MANAGED),
                credential_refs={"ssh": docker_credential_ref},
            ),
            SiteHost(
                id="uriester-docker-immich",
                provider="docker",
                host_type="lxc",
                display_name="immich",
                vmid=113,
                addresses=("192.168.0.218",),
                role="immich",
                policy=HostPolicy(
                    POLICY_READONLY,
                    reason="Host dedicat i protegit per Immich",
                ),
                credential_refs={"ssh": docker_credential_ref},
            ),
        ),
    )


SITE_CONFIG = uriester_bootstrap_site_config()
