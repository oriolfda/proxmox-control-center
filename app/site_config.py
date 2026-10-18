import json
import os
import tempfile
from dataclasses import dataclass, field
from typing import Any


SITE_CONFIG_SCHEMA_VERSION = 1
DEFAULT_SITE_CONFIG_DIR = "/app/data/site"
SITE_CONFIG_FILENAME = "site-config.json"
SITE_CONFIG_MODE_ENV = "PCC_SITE_CONFIG_MODE"
SITE_CONFIG_DIR_ENV = "PCC_SITE_CONFIG_DIR"
SITE_CONFIG_MODE_PERSISTENT = "persistent"
SITE_CONFIG_MODE_URIESTER_BOOTSTRAP = "uriester-bootstrap"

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

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("Host policy must be an object.")

        return cls(
            mode=data.get("mode"),
            reason=data.get("reason"),
            allowed_operations=tuple(data.get("allowed_operations") or ()),
        )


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
    managed_app_host: dict[str, Any] = field(default_factory=dict)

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
        if not self.policy.install_placement_allowed:
            return False

        managed = self.managed_app_host
        if not managed:
            # Compatibility hosts predate the Managed App Host document.
            return True

        # A ready adopted Managed App Host is also a valid install target.
        # Adoption deliberately does not create a managed storage root, but the
        # restricted PCC lifecycle helper can create /srv/pcc/apps lazily when
        # the user explicitly installs a new application.  Keep this canonical
        # authorization rule aligned with install_planner._host_profile().
        capabilities = set(self.capabilities)
        return (
            managed.get("schema_version") == 1
            and managed.get("readiness") == "ready"
            and bool(managed.get("validated_at"))
            and "docker" in capabilities
            and "pcc_lifecycle" in capabilities
        )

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
            "managed_app_host": dict(self.managed_app_host),
        }

        if self.vmid is not None:
            data["vmid"] = self.vmid

        if self.role:
            data["role"] = self.role

        return data

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("Site host must be an object.")

        return cls(
            id=data.get("id"),
            provider=data.get("provider"),
            host_type=data.get("type") or data.get("host_type"),
            display_name=data.get("display_name"),
            vmid=data.get("vmid"),
            addresses=tuple(data.get("addresses") or ()),
            endpoints=dict(data.get("endpoints") or {}),
            role=data.get("role"),
            labels=tuple(data.get("labels") or ()),
            storage_roots=dict(data.get("storage_roots") or {}),
            capabilities=tuple(data.get("capabilities") or ()),
            preferred_categories=tuple(
                data.get("preferred_categories") or ()
            ),
            policy=HostPolicy.from_dict(
                data.get("policy") or {"mode": POLICY_READONLY}
            ),
            credential_refs=dict(data.get("credential_refs") or {}),
            managed_app_host=dict(data.get("managed_app_host") or {}),
        )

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
            "endpoints": dict(self.endpoints),
            "managed_app_host": dict(self.managed_app_host),
        }


@dataclass(frozen=True)
class SiteConfig:
    site_id: str
    hosts: tuple[SiteHost, ...]
    providers: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    schema_version: int = SITE_CONFIG_SCHEMA_VERSION

    def __post_init__(self):
        site_id = str(self.site_id or "").strip()
        if not site_id:
            raise ValueError("Site id is required.")

        if self.schema_version != SITE_CONFIG_SCHEMA_VERSION:
            raise ValueError(
                f"Unsupported site config schema: {self.schema_version}"
            )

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

    def host_by_provider_vmid(self, provider, vmid):
        try:
            vmid = int(vmid)
        except (TypeError, ValueError):
            return None

        return next(
            (
                host
                for host in self.hosts_by_provider(provider)
                if host.vmid is not None and int(host.vmid) == vmid
            ),
            None,
        )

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

    def resource_policy(self, resource_id):
        policies = self.metadata.get("resource_policies") or {}
        data = policies.get(str(resource_id or "").strip())
        return HostPolicy.from_dict(data) if data else None

    def with_host_policy(self, host_id, policy):
        host_id = str(host_id or "").strip()
        if not isinstance(policy, HostPolicy):
            raise ValueError("Host policy is required.")
        found = False
        hosts = []
        for host in self.hosts:
            if host.id == host_id:
                found = True
                data = host.to_dict()
                data["policy"] = policy.to_dict()
                hosts.append(SiteHost.from_dict(data))
            else:
                hosts.append(host)
        if not found:
            raise ValueError("Host does not exist.")
        return SiteConfig(
            site_id=self.site_id, hosts=tuple(hosts), providers=dict(self.providers),
            metadata=dict(self.metadata), schema_version=self.schema_version,
        )

    def with_resource_policy(self, resource_id, policy):
        resource_id = str(resource_id or "").strip()
        if not resource_id:
            raise ValueError("Resource identity is required.")
        if not isinstance(policy, HostPolicy):
            raise ValueError("Host policy is required.")
        metadata = dict(self.metadata)
        policies = dict(metadata.get("resource_policies") or {})
        policies[resource_id] = policy.to_dict()
        metadata["resource_policies"] = policies
        return SiteConfig(
            site_id=self.site_id,
            hosts=self.hosts,
            providers=dict(self.providers),
            metadata=metadata,
            schema_version=self.schema_version,
        )

    @property
    def default_install_host_id(self):
        return str(self.metadata.get("default_install_host_id") or "").strip() or None

    def with_default_install_host(self, host_id):
        host_id = str(host_id or "").strip() or None
        if host_id:
            host = next((item for item in self.hosts if item.id == host_id), None)
            if host is None:
                raise ValueError("Default install host does not exist.")
            if not host.install_placement_allowed:
                raise ValueError("Default install host is not eligible for application placement.")
        metadata = dict(self.metadata)
        if host_id:
            metadata["default_install_host_id"] = host_id
        else:
            metadata.pop("default_install_host_id", None)
        return SiteConfig(
            site_id=self.site_id, hosts=self.hosts, providers=dict(self.providers),
            metadata=metadata, schema_version=self.schema_version,
        )

    def with_provider_config(self, provider, config):
        provider = str(provider or "").strip()
        if not provider:
            raise ValueError("Provider name is required.")
        if not isinstance(config, dict):
            raise ValueError("Provider configuration must be an object.")

        providers = dict(self.providers)
        providers[provider] = dict(config)

        return SiteConfig(
            site_id=self.site_id,
            hosts=self.hosts,
            providers=providers,
            metadata=dict(self.metadata),
            schema_version=self.schema_version,
        )

    def with_host(self, host):
        if not isinstance(host, SiteHost):
            raise ValueError("Site host is required.")

        hosts = [item for item in self.hosts if item.id != host.id]
        hosts.append(host)
        return SiteConfig(
            site_id=self.site_id,
            hosts=tuple(hosts),
            providers=dict(self.providers),
            metadata=dict(self.metadata),
            schema_version=self.schema_version,
        )

    def to_dict(self):
        return {
            "schema_version": self.schema_version,
            "site_id": self.site_id,
            "providers": dict(self.providers),
            "hosts": [host.to_dict() for host in self.hosts],
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("Site config must be an object.")

        schema_version = data.get("schema_version")
        if schema_version != SITE_CONFIG_SCHEMA_VERSION:
            raise UnsupportedSiteConfigSchemaError(
                f"Unsupported site config schema: {schema_version}"
            )

        return cls(
            site_id=data.get("site_id"),
            hosts=tuple(
                SiteHost.from_dict(item)
                for item in data.get("hosts") or ()
            ),
            providers=dict(data.get("providers") or {}),
            metadata=dict(data.get("metadata") or {}),
            schema_version=schema_version,
        )


class SiteConfigError(RuntimeError):
    pass


class InvalidSiteConfigError(SiteConfigError):
    pass


class UnsupportedSiteConfigSchemaError(SiteConfigError):
    pass


@dataclass(frozen=True)
class SiteConfigLoadResult:
    status: str
    config: SiteConfig
    path: str | None = None
    error: str | None = None
    mode: str = SITE_CONFIG_MODE_PERSISTENT


def empty_site_config():
    return SiteConfig(
        site_id="default",
        hosts=(),
        providers={},
        metadata={
            "purpose": "fresh-empty-site",
        },
    )


def site_config_path(root=None):
    root = root or os.environ.get(
        SITE_CONFIG_DIR_ENV,
        DEFAULT_SITE_CONFIG_DIR,
    )
    return os.path.join(root, SITE_CONFIG_FILENAME)


def _atomic_json(path, data):
    directory = os.path.dirname(path)
    os.makedirs(directory, mode=0o700, exist_ok=True)
    os.chmod(directory, 0o700)

    fd, tmp = tempfile.mkstemp(
        prefix=".site-config.",
        suffix=".tmp",
        dir=directory,
        text=True,
    )

    try:
        os.fchmod(fd, 0o600)

        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(
                data,
                handle,
                indent=2,
                ensure_ascii=False,
                sort_keys=True,
            )
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(tmp, path)
        os.chmod(path, 0o600)

        dir_fd = os.open(directory, os.O_DIRECTORY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)

    except Exception:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise


def save_site_config(config, root=None):
    path = site_config_path(root)
    _atomic_json(path, config.to_dict())
    return path


def load_persistent_site_config(root=None, create=True):
    path = site_config_path(root)

    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        config = empty_site_config()
        if create:
            save_site_config(config, root=root)
        return SiteConfigLoadResult(
            status="fresh",
            config=config,
            path=path,
        )
    except json.JSONDecodeError as exc:
        config = empty_site_config()
        return SiteConfigLoadResult(
            status="invalid",
            config=config,
            path=path,
            error=str(exc),
        )

    try:
        config = SiteConfig.from_dict(data)
    except UnsupportedSiteConfigSchemaError as exc:
        config = empty_site_config()
        return SiteConfigLoadResult(
            status="unsupported_schema",
            config=config,
            path=path,
            error=str(exc),
        )
    except Exception as exc:
        config = empty_site_config()
        return SiteConfigLoadResult(
            status="invalid",
            config=config,
            path=path,
            error=str(exc),
        )

    return SiteConfigLoadResult(
        status="valid",
        config=config,
        path=path,
    )


def load_site_config(mode=None, root=None, create=True):
    mode = (
        mode
        or os.environ.get(SITE_CONFIG_MODE_ENV)
        or SITE_CONFIG_MODE_PERSISTENT
    )

    if mode == SITE_CONFIG_MODE_URIESTER_BOOTSTRAP:
        return SiteConfigLoadResult(
            status="compatibility_bootstrap",
            config=uriester_bootstrap_site_config(),
            mode=mode,
        )

    if mode != SITE_CONFIG_MODE_PERSISTENT:
        raise ValueError(f"Unknown site config mode: {mode}")

    return load_persistent_site_config(root=root, create=create)


def activate_site_config(config, *, status="valid", path=None, mode=None):
    global SITE_CONFIG
    global SITE_CONFIG_LOAD_RESULT

    SITE_CONFIG_LOAD_RESULT = SiteConfigLoadResult(
        status=status,
        config=config,
        path=path or site_config_path(),
        mode=mode or SITE_CONFIG_MODE_PERSISTENT,
    )
    SITE_CONFIG = config
    return SITE_CONFIG_LOAD_RESULT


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


SITE_CONFIG_LOAD_RESULT = load_site_config()
SITE_CONFIG = SITE_CONFIG_LOAD_RESULT.config
