import threading
import ipaddress
import os
import json
import asyncio
import subprocess
import time
import httpx
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from app.orchestrator_inventory import read_settings_inventory
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.projects_api import router as projects_router
from app.deployer_capabilities import router as deployer_capabilities_router
from app.orchestration.check_api import router as orchestrator_check_router
from app.orchestration.qa_api import router as orchestrator_qa_router
from dotenv import load_dotenv
import app.site_config as site_config_store
import app.feature_config as feature_config_store
import app.overview_config as overview_config_store
from app.overview_widgets import widget_catalog, validate_widget, PROVIDERS, app_runtime_status, runtime_widget_rows, disk_widget_rows
from app.credential_store import (
    delete_credential,
    make_secret_ref,
    restore_credential_snapshot,
    set_credential,
    snapshot_credential,
)
from app.feature_config import (
    FEATURE_DEFINITIONS,
    merge_feature_states,
)
from app.overview_config import (
    OverviewConfig,
    VALID_POSITIONING,
    VALID_RENDERERS,
    layout_overview,
)
from app.proxmox_provider import (
    PROXMOX_CREDENTIAL_REF,
    persist_proxmox_credential,
    public_proxmox_status,
    resolve_proxmox_credentials,
    validate_proxmox_credentials,
)
from app.proxmox_bootstrap import (
    ProxmoxBootstrapError,
    bootstrap_proxmox_identity,
)
from app.update_providers import get_provider
from app.catalog_intelligence import (
    assess as catalog_assess,
    load_catalog,
    catalog_entries,
)
from app.update_pipeline import build_plan
from app.install_planner import build_install_plan
from app.host_authorization import (
    HostOperationDeniedError,
    assert_host_operation,
    host_authorization_summary,
)
from app.managed_app_hosts import (
    HostPolicyDeniedError,
    assert_preparation_authorized,
    build_candidates as build_managed_host_candidates,
    build_preflight as build_managed_host_preflight,
    build_preparation_plan,
    resource_identity as managed_host_resource_identity,
    suggested_ssh_addresses,
)
from app.install_catalog import load_install_artifacts, load_install_bundle
from app.install_requirements import extract_requirements
from app.install_defaults import resolve_install_defaults
from app.update_providers.immich_preflight import _run_remote
from app.update_providers.immich_prepare import prepare_database_backup as prepare_immich_database_backup
from app.update_providers.docker_compose_prepare import prepare_radarr_backup
from app.update_providers.docker_compose_update import execute_radarr_update
from app.update_providers.immich_update import execute_update as execute_immich_update

load_dotenv(os.environ.get("PCC_ENV_FILE", "/app/.env"))

STATIC_ROOT = os.environ.get("PCC_STATIC_ROOT", "/app/static")

DOCKER_HOSTS = site_config_store.SITE_CONFIG.legacy_docker_hosts()

SSH_KEY = site_config_store.SITE_CONFIG.provider_config("docker").get(
    "ssh_key_path",
    "/root/.ssh/controlcenter_ed25519",
)
NPM_DB_PATH = site_config_store.SITE_CONFIG.provider_config("npm").get(
    "sqlite_path"
)
REFRESH_SECONDS = 5

state = {
    "apps": [],
    "hosts": {},
    "last_refresh": None,
    "resources": [],
    "pve_last_refresh": None,
    "pve_error": None
}
managed_host_preflights = {}
managed_host_plans = {}
managed_host_host_keys = {}
managed_host_sessions = {}
managed_host_bootstraps = {}
managed_host_pending_restarts = {}
managed_host_runtime_health_cache = {}


def _managed_host_ssh_identity(address, port=22):
    normalized_address = str(address or "").strip().lower()
    if normalized_address.startswith("[") and normalized_address.endswith("]"):
        normalized_address = normalized_address[1:-1]
    return normalized_address, int(port or 22)


def _remember_managed_host_key(resource_id, address, port, scan):
    identity = _managed_host_ssh_identity(address, port)
    managed_host_host_keys[resource_id] = {
        "address": identity[0],
        "port": identity[1],
        "records": str(scan.get("records") or ""),
        "fingerprints": tuple(scan.get("fingerprints") or ()),
    }


def _managed_host_key(resource_id, address, port):
    remembered = managed_host_host_keys.get(resource_id)
    if not isinstance(remembered, dict):
        return None
    if (remembered.get("address"), remembered.get("port")) != _managed_host_ssh_identity(
        address,
        port,
    ):
        return None
    return remembered


def _managed_host_bootstrap(resource_id, access, *, strict=False):
    bootstrap = managed_host_bootstraps.get(access.get("bootstrap_id"))
    error = None
    if not bootstrap:
        error = "L'accés temporal ja no està disponible; genera instruccions noves."
    elif bootstrap.get("resource_id") != resource_id:
        error = "L'accés temporal no correspon al recurs seleccionat."
    elif bootstrap.get("expires_at", 0) <= int(time.time()):
        error = "L'accés temporal ha caducat; genera instruccions noves."
    elif _managed_host_ssh_identity(bootstrap.get("address"), bootstrap.get("port")) != _managed_host_ssh_identity(
        access.get("address"),
        access.get("port"),
    ):
        error = (
            "L'adreça SSH ha canviat des que es va fixar la fingerprint; "
            "genera instruccions noves per confirmar la nova identitat."
        )
    elif not bootstrap.get("host_key_fingerprint"):
        error = "La identitat SSH temporal no té una fingerprint fixada."
    elif access.get("host_key_fingerprint") != bootstrap.get("host_key_fingerprint"):
        error = (
            "La fingerprint SSH no correspon a l'adreça confirmada; "
            "genera instruccions noves."
        )
    if error:
        if strict:
            from app.managed_host_ssh import ManagedHostSshError
            raise ManagedHostSshError(error)
        return None
    return bootstrap


def reload_docker_hosts():
    global DOCKER_HOSTS
    DOCKER_HOSTS = site_config_store.SITE_CONFIG.legacy_docker_hosts()
    return DOCKER_HOSTS


def _docker_site_host(vmid):
    return site_config_store.SITE_CONFIG.host_by_provider_vmid(
        "docker",
        vmid,
    )


def _assert_app_operation(vmid, operation):
    return assert_host_operation(_docker_site_host(vmid), operation)


def _policy_denied_response(exc):
    return {
        "ok": False,
        "code": "policy_denied",
        "error": str(exc),
        "authorization": exc.decision,
    }


def _app_authorization(vmid):
    return host_authorization_summary(_docker_site_host(vmid))

def provider_state(
    *,
    configured,
    available=False,
    status=None,
    error=None,
    reason=None,
    **extra,
):
    if status is None:
        if not configured:
            status = "not_configured"
        elif available:
            status = "available"
        else:
            status = "unavailable"

    return {
        "configured": bool(configured),
        "available": bool(available),
        "status": status,
        "error": error,
        "reason": reason,
        **extra,
    }

def proxmox_configured():
    return bool(
        public_proxmox_status(
            site_config_store.SITE_CONFIG
        ).get("configured")
    )

def proxmox_status():
    public = public_proxmox_status(site_config_store.SITE_CONFIG)

    if not proxmox_configured():
        return {
            **public,
            "configured": False,
            "available": False,
            "status": "not_configured",
            "last_refresh": state["pve_last_refresh"],
            "error": None,
        }

    if state["pve_error"] is not None:
        return {
            **public,
            "configured": True,
            "available": False,
            "status": "unavailable",
            "last_refresh": state["pve_last_refresh"],
            "error": state["pve_error"],
        }

    return {
        **public,
        "configured": True,
        "available": True,
        "status": "available",
        "last_refresh": state["pve_last_refresh"],
        "error": None,
    }


def docker_status():
    managed_hosts = site_config_store.SITE_CONFIG.install_placement_hosts("docker")
    if not managed_hosts:
        return provider_state(
            configured=False,
            status="not_configured",
            hosts=0,
            online=0,
        )

    managed_vmids = {host.vmid for host in managed_hosts if host.vmid is not None}
    hosts = [
        host for host in (state.get("hosts", {}) or {}).values()
        if host.get("ct") in managed_vmids
    ]
    online = sum(1 for host in hosts if host.get("online"))
    errors = [
        host.get("error")
        for host in hosts
        if host.get("error")
    ]

    return provider_state(
        configured=True,
        available=online > 0,
        error=None if online > 0 else (errors[0] if errors else None),
        hosts=len(DOCKER_HOSTS),
        online=online,
        last_refresh=state["last_refresh"],
    )


def truenas_status():
    config = site_config_store.SITE_CONFIG.provider_config("truenas")
    return provider_state(
        configured=bool(config),
        available=False,
        status="unavailable" if config else "not_configured",
        host=config.get("host"),
    )


def npm_status():
    from app.npm_discovery import snapshot
    result = snapshot(site_config_store.SITE_CONFIG)
    return provider_state(
        configured=result["configured"],
        available=result["available"],
        status="available" if result["available"] else "unavailable" if result["configured"] else "not_configured",
        reason=result.get("reason"),
        source=result.get("source"),
    )


def network_status(*, probe=True):
    proxmox_config = site_config_store.SITE_CONFIG.provider_config("proxmox")
    network_ssh = proxmox_config.get("network_ssh") or {}
    configured = bool(
        network_ssh.get("host")
        and network_ssh.get("user")
        and network_ssh.get("credential_ref")
    )

    available = False
    if configured and probe:
        try:
            _pve_network_command("test -d /sys/class/net && command -v ip && command -v pveversion", timeout=5)
            available = True
        except Exception:
            pass

    return provider_state(
        configured=configured,
        available=available,
        status="available" if available else "unavailable" if configured else "not_configured",
        host=network_ssh.get("host"),
    )


def renderer_status():
    socket_path = "/run/renderer/renderer.sock"
    return provider_state(
        configured=True,
        available=os.path.exists(socket_path),
        status="available" if os.path.exists(socket_path) else "unavailable",
        socket=socket_path,
    )


def provider_statuses():
    return {
        "proxmox": proxmox_status(),
        "docker": docker_status(),
        "truenas": truenas_status(),
        "npm": npm_status(),
        "network": network_status(),
        "renderer": renderer_status(),
    }


def technical_feature_statuses():
    providers = provider_statuses()
    proxmox = providers["proxmox"]
    docker = providers["docker"]
    npm = providers["npm"]
    truenas = providers["truenas"]
    network = providers["network"]

    return {
        "overview": provider_state(configured=True, available=True),
        "containers": provider_state(
            configured=proxmox["configured"],
            available=proxmox["available"],
            status=proxmox["status"],
            provider="proxmox",
        ),
        "apps": provider_state(
            configured=docker["configured"],
            available=docker["available"],
            status=docker["status"],
            provider="docker",
        ),
        "installed_apps": provider_state(
            configured=docker["configured"],
            available=docker["available"],
            status=docker["status"],
            provider="docker",
        ),
        "discover": provider_state(configured=True, available=True),
        "install_placement": provider_state(
            configured=docker["configured"],
            available=docker["available"],
            status=docker["status"],
            provider="docker",
        ),
        "proxy": provider_state(
            configured=npm["configured"],
            available=npm["available"],
            status=npm["status"],
            provider="npm",
        ),
        "disks": {
            "status": (
                "available" if proxmox["available"] or truenas["available"]
                else "unavailable" if proxmox["configured"] or truenas["configured"]
                else "not_configured"
            ),
            "available": proxmox["available"] or truenas["available"],
            "configured": proxmox["configured"] or truenas["configured"],
            "providers": {
                "proxmox": proxmox,
                "truenas": truenas,
            },
        },
        "storage": {
            "status": (
                "available" if proxmox["available"] or truenas["available"]
                else "unavailable" if proxmox["configured"] or truenas["configured"]
                else "not_configured"
            ),
            "available": proxmox["available"] or truenas["available"],
            "configured": proxmox["configured"] or truenas["configured"],
            "providers": {
                "proxmox": proxmox,
                "truenas": truenas,
            },
        },
        "network": provider_state(
            configured=network["configured"],
            available=network["available"],
            status=network["status"],
            provider="network",
        ),
        "backups": provider_state(configured=proxmox["configured"], available=proxmox["available"], status=proxmox["status"], provider="proxmox"),
        "projects": provider_state(configured=True, available=True, status="available"),
    }


def feature_statuses():
    technical = technical_feature_statuses()
    merged = merge_feature_states(
        technical,
        feature_config_store.FEATURE_CONFIG,
    )
    for compatibility_key in (
        "installed_apps",
        "discover",
        "install_placement",
        "storage",
    ):
        if compatibility_key in technical:
            merged[compatibility_key] = technical[compatibility_key]
    return merged


def overview_metrics():
    resources = state.get("resources") or []
    running = [
        item for item in resources
        if item.get("status") == "running"
    ]
    cpu_values = [
        float(item.get("cpu") or 0)
        for item in resources
        if item.get("cpu") is not None
    ]
    memory_used = sum(int(item.get("mem") or 0) for item in resources)
    memory_total = sum(int(item.get("maxmem") or 0) for item in resources)

    apps = state.get("apps") or []
    hosts = list((state.get("hosts") or {}).values())

    return {
        "containers": {
            "resources": len(resources),
            "running": len(running),
            "vms": sum(1 for item in resources if item.get("type") == "qemu"),
            "lxcs": sum(1 for item in resources if item.get("type") == "lxc"),
            "cpu": sum(cpu_values) / len(cpu_values) if cpu_values else None,
            "memory_used": memory_used,
            "memory_total": memory_total,
        },
        "apps": {
            "installed": len(apps),
            "running": sum(1 for item in apps if app_runtime_status(item) == "En execució"),
            "hosts": len(hosts),
            "online_hosts": sum(1 for host in hosts if host.get("online")),
        },
        "disks": {
            "source": "proxmox",
            "note": "Storage enrichment depends on optional providers.",
        },
    }


def overview_payload():
    config = overview_config_store.OVERVIEW_CONFIG
    features = feature_statuses()
    try:
        layout = layout_overview(config)
        layout_status = "valid"
        layout_error = None
    except Exception as exc:
        fallback = overview_config_store.default_overview_config()
        layout = layout_overview(fallback)
        config = fallback
        layout_status = "fallback"
        layout_error = str(exc)

    zones = []
    for zone in config.zones:
        feature = features.get(zone.feature_id) or {}
        zones.append({
            **zone.to_dict(),
            "label": zone.config.get("widget", {}).get("title", FEATURE_DEFINITIONS[zone.feature_id]["label"]) if zone.type == "widget" else FEATURE_DEFINITIONS[zone.feature_id]["label"],
            "feature": feature,
            "layout": layout["grid"].get(zone.id),
            "widgets": runtime_widget_rows(zone.config["widget"], state, feature) if zone.type == "widget" else overview_zone_widgets(zone.feature_id, feature),
        })

    visible_feature_ids = {
        zone.feature_id
        for zone in config.zones
        if zone.visible
    }

    library = [
        {
            "feature_id": feature_id,
            "label": definition["label"],
            "state": features[feature_id],
            "default_zone": {
                "id": f"zone-{feature_id}",
                "type": "feature",
                "feature_id": feature_id,
                "section_id": "main",
                "size": "medium",
                "visible": True,
                "config": {},
            },
        }
        for feature_id, definition in FEATURE_DEFINITIONS.items()
        if feature_id not in {"overview", "containers", "disks", "projects"}
        and feature_id not in visible_feature_ids
        and features[feature_id]["enabled"]
    ]

    return {
        "ok": True,
        "schema_version": config.schema_version,
        "status": overview_config_store.OVERVIEW_CONFIG_LOAD_RESULT.status,
        "error": overview_config_store.OVERVIEW_CONFIG_LOAD_RESULT.error,
        "renderer": config.renderer,
        "positioning": config.positioning,
        "canvas_margin": config.canvas_margin,
        "sections": [section.to_dict() for section in config.sections],
        "zones": zones,
        "connections": [
            connection.to_dict()
            for connection in config.connections
        ],
        "layout": layout,
        "layout_status": layout_status,
        "layout_error": layout_error,
        "feature_states": features,
        "available_zones": library,
        "metrics": overview_metrics(),
        "widget_catalog": widget_catalog(),
        "widget_samples": {w["provider"]: runtime_widget_rows(w, state, features.get(w["provider"].split(".")[0], {})) for w in widget_catalog() if w["provider"] in {"apps.status", "containers.pressure"}},
        "widget_app_options": [{"id": f'{item.get("ct")}/{item.get("name")}', "label": str(item.get("name") or "")} for item in state.get("apps", [])],
        "onboarding": onboarding_journey_payload(),
    }


def overview_zone_widgets(feature_id, feature):
    status = feature.get("technical_state") or feature.get("status")
    metrics = overview_metrics()

    if feature_id == "containers":
        data = metrics["containers"]
        return [
            {"id": "resources", "label": "Recursos", "value": data["resources"]},
            {"id": "running", "label": "Running", "value": data["running"]},
            {"id": "cpu", "label": "CPU", "value": data["cpu"]},
            {
                "id": "memory",
                "label": "RAM",
                "value": data["memory_used"],
                "total": data["memory_total"],
            },
        ]

    if feature_id == "disks":
        return [
            {"id": "state", "label": "Estat", "value": status},
            {"id": "source", "label": "Font", "value": "Proxmox"},
        ]

    if feature_id == "apps":
        data = metrics["apps"]
        return [
            {"id": "installed", "label": "Apps", "value": data["installed"]},
            {"id": "running", "label": "Running", "value": data["running"]},
            {"id": "hosts", "label": "Hosts", "value": data["hosts"]},
        ]

    return [
        {"id": "state", "label": "Estat", "value": status},
    ]


def unavailable_response(feature, status, message, **extra):
    return {
        "ok": True,
        "feature": feature,
        "status": status.get("status"),
        "configured": bool(status.get("configured")),
        "available": bool(status.get("available")),
        "message": message,
        **extra,
    }


def proxmox_origin_suggestion():
    value = os.environ.get("PCC_PROXMOX_ORIGIN_URL", "")
    if not value.startswith("https://") or not value.endswith(":8006"):
        return ""
    try:
        address = ipaddress.IPv4Address(value[8:-5])
    except ValueError:
        return ""
    if address.is_loopback or address.is_link_local or address.is_unspecified or address.is_multicast:
        return ""
    return f"https://{address}:8006"


def setup_status_payload():
    load = site_config_store.SITE_CONFIG_LOAD_RESULT
    proxmox = proxmox_status()
    site = {
        "status": load.status,
        "mode": load.mode,
        "path": load.path,
        "error": load.error,
        "hosts": len(site_config_store.SITE_CONFIG.hosts),
    }

    if load.status in ("invalid", "unsupported_schema"):
        reason = (
            "unsupported_site_config_schema"
            if load.status == "unsupported_schema"
            else "invalid_site_config"
        )
        return {
            "ok": True,
            "status": "recovery_required",
            "setup_required": False,
            "reason": reason,
            "site_config": site,
            "providers": {"proxmox": proxmox},
        }

    provider_config = (
        site_config_store.SITE_CONFIG.provider_config("proxmox")
    )
    credential_ref = provider_config.get("credential_ref")
    credential = proxmox.get("credential") or {}
    credential_present = bool(credential.get("configured"))

    if provider_config and credential_ref and not credential_present:
        reason = "proxmox_credential_missing"
    elif provider_config and not proxmox.get("configured"):
        reason = "proxmox_configuration_incomplete"
    elif not proxmox.get("configured"):
        reason = (
            "fresh_site"
            if load.status == "fresh"
            else "proxmox_not_configured"
        )
    else:
        reason = None

    if reason:
        return {
            "ok": True,
            "status": "setup_required",
            "setup_required": True,
            "reason": reason,
            "proxmox_url_suggestion": proxmox_origin_suggestion() if not provider_config else "",
            "site_config": site,
            "providers": {"proxmox": proxmox},
        }

    return {
        "ok": True,
        "status": "complete",
        "setup_required": False,
        "reason": "proxmox_unavailable"
            if not proxmox.get("available")
            else None,
        "site_config": site,
        "providers": {"proxmox": proxmox},
    }


def onboarding_journey_payload():
    """Presentation model derived from provider, feature and inventory state."""
    setup = setup_status_payload()
    providers = provider_statuses()
    features = feature_statuses()
    metrics = overview_metrics()

    proxmox = providers["proxmox"]
    resource_discovery_ready = bool(
        proxmox.get("available")
        and state.get("pve_last_refresh") is not None
    )
    if not proxmox.get("configured"):
        proxmox_state = "setup_required"
        proxmox_summary = "Connecta el teu servidor o cluster Proxmox."
    elif proxmox.get("available"):
        proxmox_state = "ready"
        proxmox_summary = "Connectat"
    else:
        proxmox_state = "attention"
        proxmox_summary = "Configurat, però no disponible"

    items = [{
        "id": "proxmox",
        "label": "Proxmox",
        "required": True,
        "optional": False,
        "state": proxmox_state,
        "summary": proxmox_summary,
        "summary_key": proxmox_summary,
        "summary_params": {},
        "action": "proxmox" if proxmox_state != "ready" else None,
        "action_label": "Connectar Proxmox" if not proxmox.get("configured") else "Revisar connexió",
        "action_available": True,
    }]

    for feature_id, definition in FEATURE_DEFINITIONS.items():
        metadata = definition.get("onboarding")
        if not metadata:
            continue
        feature = features[feature_id]
        if feature_id == "proxy" and not feature.get("available"):
            continue
        core_discovery_feature = feature_id in {"containers", "disks"}
        feature_ready = bool(feature.get("available"))
        if core_discovery_feature:
            feature_ready = feature_ready and resource_discovery_ready

        summary_key = None
        summary_params = {}
        if feature_id == "containers" and feature_ready:
            summary = f"Ready · {metrics['containers']['resources']} recursos"
            summary_key = "Ready · {count} recursos"
            summary_params = {"count": metrics["containers"]["resources"]}
        elif feature_id == "apps" and feature.get("available"):
            managed = len(
                site_config_store.SITE_CONFIG.install_placement_hosts("docker")
            )
            summary = f"Ready · {managed} Managed App Host"
            summary_key = "Ready · {count} Managed App Host"
            summary_params = {"count": managed}
        elif feature_ready:
            summary = "Disponible"
        elif core_discovery_feature and proxmox.get("available"):
            summary = "Esperant el primer descobriment de recursos"
        elif feature.get("status") == "not_configured":
            summary = (
                "Necessita un Managed App Host"
                if feature_id == "apps"
                else "Configuració pendent"
            )
        elif feature.get("status") == "unsupported":
            summary = "No suportat en aquesta instal·lació"
        else:
            summary = "Configurat, però no disponible"

        if feature.get("enabled") is False:
            state_name = "disabled"
        elif feature_ready:
            state_name = "ready"
        elif feature.get("status") == "not_configured":
            state_name = "setup_required"
        elif feature.get("status") == "unsupported":
            state_name = "unavailable"
        else:
            state_name = "attention"

        action = metadata.get("action") if (
            state_name in {"setup_required", "attention"}
            or (feature_id == "apps" and metadata.get("action") == "managed_app_host")
        ) else None
        items.append({
            "id": feature_id,
            "label": definition["label"],
            "required": bool(metadata.get("core")),
            "optional": not bool(metadata.get("core")),
            "state": state_name,
            "summary": summary,
            "summary_key": summary_key or summary,
            "summary_params": summary_params,
            "action": action,
            "action_label": (
                "Gestionar hosts"
                if action == "managed_app_host"
                else "Configurar"
                if action
                else None
            ),
            "action_available": action == "proxmox",
            "priority": int(metadata.get("priority", 100)),
            "guidance_skipped": bool(feature.get("guidance_skipped")),
        })

    required_pending = [
        item for item in items
        if item["required"] and item["state"] != "ready"
    ]
    optional_pending = [
        item for item in items
        if item["optional"]
        and item["state"] in {"setup_required", "attention"}
    ]
    optional_next = [
        item for item in optional_pending
        if not item.get("guidance_skipped")
    ]
    next_item = (required_pending or optional_next or [None])[0]
    return {
        "status": (
            "setup_required" if required_pending
            else "optional_setup" if optional_pending
            else "complete"
        ),
        "prominent": bool(required_pending),
        "core_ready": not bool(required_pending),
        "pending_optional_count": len(optional_pending),
        "resource_discovery_ready": resource_discovery_ready,
        "setup": setup,
        "items": items,
        "next_action": next_item,
    }


def pve_headers():
    return resolve_proxmox_credentials(
        site_config_store.SITE_CONFIG
    ).headers()

async def pve_get(path, params=None):
    credentials = resolve_proxmox_credentials(
        site_config_store.SITE_CONFIG
    )

    async with httpx.AsyncClient(
        verify=credentials.verify_tls,
        timeout=10,
    ) as client:
        r = await client.get(
            f"{credentials.url.rstrip('/')}/api2/json{path}",
            headers=credentials.headers(),
            params=params,
        )
        r.raise_for_status()
        return r.json()["data"]

async def pve_post(path, data=None):
    credentials = resolve_proxmox_credentials(
        site_config_store.SITE_CONFIG
    )

    timeout = httpx.Timeout(
        connect=10.0,
        read=90.0,
        write=10.0,
        pool=10.0
    )

    async with httpx.AsyncClient(
        verify=credentials.verify_tls,
        timeout=timeout
    ) as client:
        r = await client.post(
            f"{credentials.url.rstrip('/')}/api2/json{path}",
            headers=credentials.headers(),
            data=data
        )
        r.raise_for_status()
        return r.json()["data"]


async def pve_put(path, data=None):
    credentials = resolve_proxmox_credentials(
        site_config_store.SITE_CONFIG
    )
    async with httpx.AsyncClient(
        verify=credentials.verify_tls,
        timeout=30,
    ) as client:
        response = await client.put(
            f"{credentials.url.rstrip('/')}/api2/json{path}",
            headers=credentials.headers(),
            data=data,
        )
        response.raise_for_status()
        return response.json()["data"]

def normalize_resource(r):
    return {
        "id": r.get("id"),
        "vmid": r.get("vmid"),
        "name": r.get("name"),
        "type": r.get("type"),
        "node": r.get("node"),
        "status": r.get("status"),
        "tags": r.get("tags"),
        "cpu": r.get("cpu", 0),
        "maxcpu": r.get("maxcpu", 0),
        "mem": r.get("mem", 0),
        "maxmem": r.get("maxmem", 0),
        "uptime": r.get("uptime", 0),
        "diskread": r.get("diskread", 0),
        "diskwrite": r.get("diskwrite", 0),
        # Proxmox exposes current root/guest disk usage and provisioned capacity
        # on cluster resources. Keep these in the canonical resource snapshot so
        # Containers, detail and background refresh all use one source.
        "disk": r.get("disk", 0),
        "maxdisk": r.get("maxdisk", 0),
        "netin": r.get("netin", 0),
        "netout": r.get("netout", 0),
    }

async def refresh_pve_resources():
    if not proxmox_configured():
        state["resources"] = []
        state["pve_last_refresh"] = None
        state["pve_error"] = None
        return

    try:
        resources = await pve_get(
            "/cluster/resources?type=vm"
        )

        state["resources"] = [
            normalize_resource(r)
            for r in resources
        ]
        state["pve_last_refresh"] = int(time.time())
        state["pve_error"] = None

    except Exception as e:
        # Conservem sempre l'última informació bona.
        state["pve_error"] = type(e).__name__


def component_health(container_state, health=""):
    if container_state != "running":
        return False
    return health not in ("unhealthy", "starting")

def cpu_percent(stats):
    try:
        cpu_delta = (
            stats["cpu_stats"]["cpu_usage"]["total_usage"] -
            stats["precpu_stats"]["cpu_usage"]["total_usage"]
        )
        system_delta = (
            stats["cpu_stats"]["system_cpu_usage"] -
            stats["precpu_stats"]["system_cpu_usage"]
        )
        cpus = stats["cpu_stats"].get("online_cpus", 1)

        if cpu_delta > 0 and system_delta > 0:
            return round(
                cpu_delta / system_delta * cpus * 100,
                1
            )
    except Exception:
        pass

    return 0.0

def memory_usage(stats):
    try:
        mem = stats["memory_stats"]
        usage = mem.get("usage", 0)
        cache = mem.get("stats", {}).get(
            "inactive_file",
            0
        )
        return max(0, usage - cache)
    except Exception:
        return 0

def make_projects(host, containers):
    projects = {}
    deploy_only_by_project = {}

    # Primer determinem quins serveis són jobs de desplegament.
    for c in containers:
        labels = c.get("labels") or {}
        project = labels.get(
            "com.docker.compose.project"
        )

        if not project:
            continue

        depends_on = labels.get(
            "com.docker.compose.depends_on",
            ""
        )

        deploy_only = deploy_only_by_project.setdefault(
            project,
            set()
        )

        for dependency in depends_on.split(","):
            parts = dependency.split(":")

            if (
                len(parts) >= 2
                and parts[1]
                == "service_completed_successfully"
            ):
                deploy_only.add(parts[0])

    # Construïm l'app només amb components runtime.
    for c in containers:
        labels = c.get("labels") or {}
        project = labels.get(
            "com.docker.compose.project"
        )
        service = labels.get(
            "com.docker.compose.service"
        )

        name = c.get("name", "unknown")

        deployment_type = "compose" if project else "standalone"
        if not project:
            project = name
        key = (deployment_type, project)

        is_oneoff = (
            str(
                labels.get(
                    "com.docker.compose.oneoff",
                    ""
                )
            ).lower()
            == "true"
        )

        is_deploy_only = (
            bool(service)
            and service
            in deploy_only_by_project.get(
                project,
                set()
            )
        )

        if is_oneoff or is_deploy_only:
            continue

        if key not in projects:
            projects[key] = {
                "id": f"ct{host['ct']}:{project}",
                "name": project,
                "deployment_type": deployment_type,
                "host": host["name"],
                "ct": host["ct"],
                "healthy": True,
                "cpu": 0.0,
                "memory": 0,
                "compose_dir": labels.get(
                    "com.docker.compose.project.working_dir",
                    ""
                ),
                "compose_file": labels.get(
                    "com.docker.compose.project.config_files",
                    ""
                ),
                "components": []
            }

        healthy = component_health(
            c.get("state", ""),
            c.get("health", "")
        )

        if not healthy:
            projects[key]["healthy"] = False

        projects[key]["cpu"] += c.get(
            "cpu",
            0
        )
        projects[key]["memory"] += c.get(
            "memory",
            0
        )

        projects[key]["components"].append({
            "name": name,
            "service": service or name,
            "image": c.get("image", ""),
            "state": c.get("state", ""),
            "health": c.get("health", ""),
            "status": c.get("status", ""),
            "ports": c.get("ports", ""),
            "cpu": c.get("cpu", 0),
            "memory": c.get("memory", 0)
        })

    # Preserve existing Compose identities and ordinary standalone identities.
    # A colon cannot occur in a Docker container or Compose project name.
    for (kind, name), project in projects.items():
        if ("compose", name) in projects and ("standalone", name) in projects:
            project["name"] = f"{kind}:{name}"
            project["id"] = f"ct{host['ct']}:{kind}:{name}"
        project["deployment_name"] = name
        project["cpu"] = round(
            project["cpu"],
            1
        )

    return list(projects.values())


def discover_local(host):
    transport = httpx.HTTPTransport(
        uds="/var/run/docker.sock"
    )

    containers = []

    with httpx.Client(
        transport=transport,
        base_url="http://docker",
        timeout=10
    ) as client:
        r = client.get("/containers/json?all=true")
        r.raise_for_status()

        for c in r.json():
            cid = c["Id"]
            names = c.get("Names") or []
            name = (
                names[0].lstrip("/")
                if names else cid[:12]
            )

            inspect = client.get(
                f"/containers/{cid}/json"
            ).json()

            state_info = inspect.get("State", {})
            health = state_info.get(
                "Health", {}
            ).get("Status", "")

            cpu = 0.0
            memory = 0

            if c.get("State") == "running":
                try:
                    stats = client.get(
                        f"/containers/{cid}/stats"
                        "?stream=false"
                    ).json()

                    cpu = cpu_percent(stats)
                    memory = memory_usage(stats)
                except Exception:
                    pass

            ports = []
            seen = set()

            for p in c.get("Ports") or []:
                private = p.get("PrivatePort")
                public = p.get("PublicPort")
                proto = p.get("Type", "tcp")

                if public:
                    text = (
                        f"{public}->{private}/{proto}"
                    )
                else:
                    text = f"{private}/{proto}"

                if text not in seen:
                    ports.append(text)
                    seen.add(text)

            containers.append({
                "name": name,
                "labels": c.get("Labels") or {},
                "image": c.get("Image", ""),
                "state": c.get("State", ""),
                "health": health,
                "status": c.get("Status", ""),
                "ports": ", ".join(ports),
                "cpu": cpu,
                "memory": memory
            })

    return make_projects(host, containers)


def _legacy_docker_remote(host, command, timeout=20):
    result = subprocess.run(
        [
            "ssh", "-i", host.get("ssh_key_path", SSH_KEY),
            "-o", "BatchMode=yes", "-o", "ConnectTimeout=3",
            "-o", "StrictHostKeyChecking=yes", "-o", "UpdateHostKeys=no",
            f"controlcenter@{host['ip']}", command,
        ],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if result.returncode != 0:
        raise RuntimeError(
            result.stderr.strip() or result.stdout.strip() or "SSH failed"
        )
    return result.stdout.strip()

def discover_remote(host):
    if host.get("managed_app_host"):
        from app.remote import run as remote_run
        output = remote_run(
            host,
            "sudo -n /usr/local/sbin/controlcenter-install inventory",
            20,
        )
    else:
        output = _legacy_docker_remote(
            host,
            "docker ps -a --format '{{json .}}'; "
            "echo '__STATS__'; "
            "docker stats --no-stream --format '{{json .}}'",
            12,
        )

    ps_lines = []
    stats_lines = []
    target = ps_lines

    for line in output.splitlines():
        if line.strip() == "__STATS__":
            target = stats_lines
            continue
        if line.strip():
            target.append(line)

    stats = {}

    for line in stats_lines:
        try:
            x = json.loads(line)

            name = (
                x.get("Name")
                or x.get("Container")
                or ""
            )

            cpu_text = (
                x.get("CPUPerc")
                or x.get("CPU %")
                or "0%"
            )

            mem_text = (
                x.get("MemUsage")
                or x.get("Mem Usage")
                or "0B / 0B"
            )

            cpu = float(
                cpu_text.replace("%", "").strip()
            )

            used = mem_text.split("/", 1)[0].strip()

            multipliers = {
                "B": 1,
                "kB": 1000,
                "KB": 1000,
                "KiB": 1024,
                "MB": 1000 ** 2,
                "MiB": 1024 ** 2,
                "GB": 1000 ** 3,
                "GiB": 1024 ** 3,
            }

            memory = 0

            for unit in sorted(
                multipliers,
                key=len,
                reverse=True
            ):
                if used.endswith(unit):
                    value = used[:-len(unit)].strip()
                    memory = int(
                        float(value) * multipliers[unit]
                    )
                    break

            stats[name] = {
                "cpu": cpu,
                "memory": memory
            }

        except Exception:
            continue

    containers = []

    for line in ps_lines:
        try:
            x = json.loads(line)
        except Exception:
            continue

        name = x.get("Names", "")
        image = x.get("Image", "")
        state = x.get("State", "")
        status = x.get("Status", "")

        labels = {}

        raw_labels = x.get("Labels", "")

        if raw_labels:
            import re

            label_items = re.split(
                r",(?=[A-Za-z0-9_.-]+=)",
                raw_labels
            )

            for item in label_items:
                if "=" in item:
                    key, value = item.split("=", 1)
                    labels[key] = value

        health = ""

        lower_status = status.lower()

        if "(healthy)" in lower_status:
            health = "healthy"
        elif "(unhealthy)" in lower_status:
            health = "unhealthy"
        elif "health: starting" in lower_status:
            health = "starting"

        metric = stats.get(
            name,
            {"cpu": 0.0, "memory": 0}
        )

        containers.append({
            "name": name,
            "labels": labels,
            "image": image,
            "state": state,
            "health": health,
            "status": status,
            "ports": x.get("Ports", ""),
            "cpu": metric["cpu"],
            "memory": metric["memory"]
        })

    return make_projects(host, containers)

def discover_host(host):
    if host.get("local"):
        return discover_local(host)

    return discover_remote(host)

async def refresh_host(host):
    now = int(time.time())

    try:
        apps = await asyncio.to_thread(
            discover_host,
            host
        )

        state["hosts"][str(host["ct"])] = {
            "ct": host["ct"],
            "name": host["name"],
            "ip": host["ip"],
            "online": True,
            "last_seen": now,
            "error": None
        }

        existing = [
            a for a in state["apps"]
            if a["ct"] != host["ct"]
        ]

        state["apps"] = existing + apps

    except Exception as exc:
        old = state["hosts"].get(
            str(host["ct"]),
            {}
        )

        state["hosts"][str(host["ct"])] = {
            "ct": host["ct"],
            "name": host["name"],
            "ip": host["ip"],
            "online": False,
            "last_seen": old.get("last_seen"),
            "error": str(exc)
        }

async def collector():
    while True:
        await asyncio.gather(*[
            refresh_host(host)
            for host in DOCKER_HOSTS
        ])

        state["apps"].sort(
            key=lambda x: (
                x["ct"],
                x["name"].lower()
            )
        )

        state["last_refresh"] = int(time.time())

        await refresh_pve_resources()

        await asyncio.sleep(REFRESH_SECONDS)

@asynccontextmanager
async def lifespan(app):
    await asyncio.gather(*[
        refresh_host(host)
        for host in DOCKER_HOSTS
    ])

    await refresh_pve_resources()

    task = asyncio.create_task(
        collector()
    )

    yield

    task.cancel()

app = FastAPI(
    title="Proxmox Control Center",
    lifespan=lifespan
)

from app import ssh_settings
from app.remote import run as ssh_run, _ssh_command as shared_ssh_command

@app.get("/api/security/ssh")
def ssh_inventory():
    return ssh_settings.inventory()

@app.post("/api/security/ssh/identity")
async def ssh_generate(request: Request):
    return ssh_settings.generate((await request.json()).get("label"))

@app.post("/api/security/ssh/import")
async def ssh_import(request: Request):
    if request.url.scheme != "https":
        return {"ok": False, "error": "La importació de claus requereix HTTPS."}
    try:
        return await asyncio.to_thread(ssh_settings.import_identity, await request.json())
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError):
        return {"ok": False, "error": "No s’ha pogut importar la clau. Comprova que sigui vàlida i sense contrasenya."}

@app.post("/api/security/ssh/reuse")
async def ssh_reuse(request: Request):
    try:
        return await asyncio.to_thread(ssh_settings.reuse_network, await request.json())
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        return {"ok": False, "error": str(exc)}

@app.post("/api/security/ssh/prepare")
async def ssh_prepare(request: Request):
    try:
        return await asyncio.to_thread(ssh_settings.prepare, await request.json())
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        return {"ok": False, "error": str(exc)}

@app.post("/api/security/ssh/network")
async def ssh_configure(request: Request):
    try:
        return await asyncio.to_thread(ssh_settings.configure, await request.json())
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        return {"ok": False, "error": str(exc)}

app.include_router(projects_router)
app.include_router(deployer_capabilities_router)
app.include_router(orchestrator_check_router)
app.include_router(orchestrator_qa_router)


@app.get("/api/orchestrators/check")
async def orchestrator_existing_projects_check():
    """Explicit read-only connectivity test through the existing Projects provider."""
    from fastapi.responses import JSONResponse
    from app.project_provider import read_project_inventory
    from app.project_sources import ProjectSourceError

    try:
        snapshot = await read_project_inventory(site_config_store.SITE_CONFIG)
        projects = snapshot.get("projects") if isinstance(snapshot, dict) else None
        if not isinstance(projects, list):
            raise ValueError("Unexpected inventory")
        return JSONResponse(
            content={"ok": True, "id": "projects-provider",
                     "status": "reachable", "project_count": len(projects),
                     "native_v1_compatible": False},
            headers={"Cache-Control": "no-store"},
        )
    except (ProjectSourceError, ValueError, TypeError):
        return JSONResponse(
            status_code=503,
            content={"ok": False, "id": "projects-provider", "status": "unavailable",
                     "native_v1_compatible": False},
            headers={"Cache-Control": "no-store"},
        )


@app.get("/api/orchestrators")
async def orchestrator_inventory():
    """Public read-only metadata; never connects to orchestrators."""
    return read_settings_inventory(site_config_store.SITE_CONFIG)


@app.get("/api/health")
async def health():
    return {
        "source_commit": __import__("os").environ.get("PCC_SOURCE_COMMIT", "unknown"),
        "status": "ok",
        "last_refresh": state["last_refresh"],
        "hosts": state["hosts"],
        "providers": provider_statuses(),
        "features": feature_statuses(),
        "site_config": {
            "status": site_config_store.SITE_CONFIG_LOAD_RESULT.status,
            "mode": site_config_store.SITE_CONFIG_LOAD_RESULT.mode,
            "path": site_config_store.SITE_CONFIG_LOAD_RESULT.path,
            "error": site_config_store.SITE_CONFIG_LOAD_RESULT.error,
            "hosts": len(site_config_store.SITE_CONFIG.hosts),
        },
        "feature_config": {
            "status": feature_config_store.FEATURE_CONFIG_LOAD_RESULT.status,
            "path": feature_config_store.FEATURE_CONFIG_LOAD_RESULT.path,
            "error": feature_config_store.FEATURE_CONFIG_LOAD_RESULT.error,
        },
        "overview_config": {
            "status": overview_config_store.OVERVIEW_CONFIG_LOAD_RESULT.status,
            "path": overview_config_store.OVERVIEW_CONFIG_LOAD_RESULT.path,
            "error": overview_config_store.OVERVIEW_CONFIG_LOAD_RESULT.error,
            "renderer": overview_config_store.OVERVIEW_CONFIG.renderer,
            "positioning": overview_config_store.OVERVIEW_CONFIG.positioning,
        },
        "pve": {
            "configured": proxmox_configured(),
            "online": proxmox_status()["available"],
            "last_refresh": state["pve_last_refresh"],
            "error": state["pve_error"],
            "status": proxmox_status()["status"],
        }
    }


@app.get("/api/features")
async def features():
    return {
        "ok": True,
        "schema_version": feature_config_store.FEATURE_CONFIG.schema_version,
        "status": feature_config_store.FEATURE_CONFIG_LOAD_RESULT.status,
        "features": feature_statuses(),
    }


@app.put("/api/features/{feature_id}")
async def set_feature_enabled(feature_id: str, request: Request):
    body = await request.json()
    try:
        if feature_id == "proxy" and body.get("enabled") and not (await asyncio.to_thread(npm_status)).get("available"):
            raise ValueError("Nginx Proxy Manager no disponible")
        updated = feature_config_store.FEATURE_CONFIG.with_enabled(
            feature_id,
            bool(body.get("enabled")),
        )
        path = feature_config_store.save_feature_config(updated)
        feature_config_store.activate_feature_config(updated, path=path)
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }

    return {
        "ok": True,
        "feature": feature_statuses().get(feature_id),
        "features": feature_statuses(),
    }


@app.put("/api/features/{feature_id}/guidance")
async def set_feature_guidance(feature_id: str, request: Request):
    body = await request.json()
    try:
        updated = feature_config_store.FEATURE_CONFIG.with_setup_skipped(
            feature_id,
            bool(body.get("skipped")),
        )
        path = feature_config_store.save_feature_config(updated)
        feature_config_store.activate_feature_config(updated, path=path)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    return {
        "ok": True,
        "feature": feature_statuses().get(feature_id),
        "features": feature_statuses(),
    }


@app.get("/api/overview")
async def overview():
    await refresh_truenas_memory()
    return overview_payload()

_tn_memory_at = -60
_tn_memory_lock = asyncio.Lock()

async def refresh_truenas_memory():
    global _tn_memory_at
    async with _tn_memory_lock:
        if time.monotonic() - _tn_memory_at < 60:
            return
        _tn_memory_at = time.monotonic()
        config = site_config_store.SITE_CONFIG.provider_config("truenas")
        state.pop("truenas_memory", None)
        if not config:
            return
        try:
            command = "cat /proc/meminfo; cat /proc/spl/kstat/zfs/arcstats"
            if config.get("credential_ref") and config.get("host_key_records"):
                raw = await asyncio.to_thread(ssh_run, ssh_settings.network_host(config), command, timeout=10)
            else:
                proc = await asyncio.to_thread(subprocess.run, ["ssh", "-i", config.get("ssh_key_path", SSH_KEY), "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "-o", "StrictHostKeyChecking=yes", f"{config.get('ssh_user','truenas_admin')}@{config.get('host')}", command], capture_output=True, text=True, timeout=10, check=True)
                raw = proc.stdout
            from app.overview_widgets import parse_truenas_memory
            state["truenas_memory"] = parse_truenas_memory(raw)
        except Exception:
            pass



import asyncio as _overview_asyncio
_overview_disk_lock = _overview_asyncio.Lock()
_overview_disk_cache = None


@app.get("/api/overview/widgets/disks")
async def overview_disk_widgets():
    global _overview_disk_cache
    async with _overview_disk_lock:
        now = time.monotonic()
        if not _overview_disk_cache or now - _overview_disk_cache[0] >= 60:
            storage = await get_storage()
            _overview_disk_cache = (time.monotonic(), storage)
        storage = _overview_disk_cache[1]
    return {"ok": True, "zones": {
        zone.id: disk_widget_rows(zone.config["widget"], storage)
        for zone in overview_config_store.OVERVIEW_CONFIG.zones
        if zone.type == "widget" and zone.visible and zone.config["widget"]["provider"] in {"disks.temperature", "disks.health"}
    }}


_overview_module_cache = {}
_overview_rate_samples = {}
_overview_rate_history = {}
_overview_module_lock = asyncio.Lock()


@app.get("/api/overview/widgets/modules")
async def overview_module_widgets(samples: bool = False):
    from app.overview_widgets import module_widget_rows, attention_rows
    from app.project_provider import read_project_inventory
    definitions = {w["provider"]: w for w in widget_catalog()}
    async def proxy_widget_data():
        hosts, health = await asyncio.gather(proxy_hosts(), proxy_health())
        return {**hosts, "checks": health.get("checks", {}).get("domains", {}), "checks_ok": health.get("ok", False)}
    async def infrastructure_widget_data():
        return {"features": feature_statuses()}
    async def resource_widget_data():
        nodes = await pve_get("/nodes")
        names = {row["node"] for row in nodes if row.get("node")}
        configured = site_config_store.SITE_CONFIG.provider_config("proxmox").get("default_node")
        if configured in names:
            node = configured
        elif len(names) == 1:
            node = next(iter(names))
        else:
            node = (await asyncio.to_thread(_pve_network_command, "hostname -s", 10)).strip()
            if node not in names:
                raise RuntimeError("Proxmox resource node unavailable")
        return await pve_get(f"/nodes/{node}/status")
    async def internet_widget_data():
        return {"tests": await asyncio.to_thread(_network_load_last_speedtests)}
    async def rate_widget_data(kind):
        now = time.monotonic()
        if kind == "traffic":
            network = await get_network()
            if not network.get("ok"):
                return network
            counters = {i["name"]: (i.get("statistics", {}).get("rx_bytes"), i.get("statistics", {}).get("tx_bytes")) for i in network.get("interfaces", [])}
        else:
            counters = {str(i["vmid"]): (i.get("diskread"), i.get("diskwrite")) for i in state.get("resources", []) if i.get("vmid") and i.get("status") == "running"}
        previous = _overview_rate_samples.get(kind)
        _overview_rate_samples[kind] = (now, counters)
        rates = []
        if previous and now > previous[0]:
            for key, values in counters.items():
                old = previous[1].get(key)
                if old and all(isinstance(v, (int, float)) for v in (*values, *old)) and all(v >= o for v, o in zip(values, old)):
                    rates.append({"id": key, "label": key, "values": [(v-o)/(now-previous[0]) for v,o in zip(values,old)]})
        history = _overview_rate_history.setdefault(kind, {})
        for item in rates:
            points = history.setdefault(item["id"], [])
            points.append({"t": now, "values": item["values"]})
            points[:] = [p for p in points if now - p["t"] <= 1800][-360:]
            item["history"] = points.copy()
        for key in list(history):
            if key not in counters:
                del history[key]
        return {"rates": rates}
    providers = {
        "backups.coverage": get_backups,
        "overview.infrastructure": infrastructure_widget_data,
        "overview.resources": resource_widget_data,
        "overview.capacity": get_storage,
        "overview.zfs": get_storage,
        "overview.ssl": proxy_hosts,
        "overview.io": lambda: rate_widget_data("io"),
        "overview.traffic": lambda: rate_widget_data("traffic"),
        "overview.internet": internet_widget_data,
        "overview.deployments": lambda: read_project_inventory(site_config_store.SITE_CONFIG),
        "projects.pending": lambda: read_project_inventory(site_config_store.SITE_CONFIG),
        "network.interfaces": get_network,
        "proxy.domains": proxy_widget_data,
    }
    zones = [z for z in overview_config_store.OVERVIEW_CONFIG.zones
             if z.type == "widget" and z.visible and z.config["widget"]["provider"] in providers]
    attention = [z for z in overview_config_store.OVERVIEW_CONFIG.zones if z.type == "widget" and z.visible and z.config["widget"]["provider"] == "overview.attention"]
    wanted = set(providers) if samples or attention else {z.config["widget"]["provider"] for z in zones}
    async def read(provider):
        async with _overview_module_lock:
            cache_key = {"overview.capacity": "storage", "overview.zfs": "storage", "overview.deployments": "projects.pending"}.get(provider, provider)
            cached = _overview_module_cache.get(cache_key)
            interval = min((z.config["widget"].get("refresh_seconds", 60) for z in zones if z.config["widget"]["provider"] == provider), default=60) if provider in {"overview.traffic", "overview.io", "overview.resources", "network.interfaces", "overview.internet"} else 60
            if cached and time.monotonic() - cached[0] < interval:
                return provider, cached[1]
            try:
                data = await providers[provider]()
            except Exception:
                data = {"ok": False}
            _overview_module_cache[cache_key] = (time.monotonic(), data)
            return provider, data
    data = dict(await asyncio.gather(*(read(p) for p in wanted)))
    result = {z.id: module_widget_rows(z.config["widget"], data[z.config["widget"]["provider"]]) for z in zones}
    sample_rows = {p: module_widget_rows(definitions[p], value) for p, value in data.items()}
    if attention or samples:
        features = feature_statuses()
        sources = dict(sample_rows)
        for provider, feature in (("apps.status", "apps"), ("containers.pressure", "containers")):
            sources[provider] = runtime_widget_rows(definitions[provider], state, features.get(feature, {}))
        try:
            storage = await get_storage()
            sources["disks.temperature"] = disk_widget_rows(definitions["disks.temperature"], storage)
        except Exception:
            sources["disks.temperature"] = [{"id":"unknown","label":"Discos","value":"No disponibles"}]
        issues = attention_rows(sources)
        sample_rows["overview.attention"] = issues
        for z in attention:
            result[z.id] = issues
    return {"ok": True, "zones": result, "samples": sample_rows}


@app.get("/api/overview/widgets/catalog")
async def overview_widget_catalog():
    return {"ok": True, "widgets": widget_catalog()}


@app.post("/api/overview/widgets/validate")
async def overview_widget_validate(request: Request):
    try:
        raw = await request.body()
        if len(raw) > 65536:
            raise ValueError("Widget document too large")
        return {"ok": True, "widget": validate_widget(await request.json())}
    except (ValueError, TypeError) as exc:
        return {"ok": False, "error": str(exc)}


def _overview_config_from_payload(body):
    payload = {
        "schema_version": body.get("schema_version", 1),
        "renderer": body.get("renderer")
            or overview_config_store.OVERVIEW_CONFIG.renderer,
        "positioning": body.get("positioning")
            or overview_config_store.OVERVIEW_CONFIG.positioning,
        "canvas_margin": body.get(
            "canvas_margin",
            overview_config_store.OVERVIEW_CONFIG.canvas_margin,
        ),
        "sections": body.get("sections")
            or [
                section.to_dict()
                for section in overview_config_store.OVERVIEW_CONFIG.sections
            ],
        "zones": body.get("zones") or [],
        "connections": body.get("connections") or [],
    }
    return OverviewConfig.from_dict(payload)


@app.put("/api/overview")
async def save_overview(request: Request):
    body = await request.json()
    try:
        config = _overview_config_from_payload(body)
        layout_overview(config)
        path = overview_config_store.save_overview_config(config)
        overview_config_store.activate_overview_config(config, path=path)
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }

    return overview_payload()


@app.put("/api/overview/renderer")
async def save_overview_renderer(request: Request):
    body = await request.json()
    renderer = str(body.get("renderer") or "").strip()
    if renderer not in VALID_RENDERERS:
        return {"ok": False, "error": "Invalid overview renderer."}

    config = overview_config_store.OVERVIEW_CONFIG.with_renderer(renderer)
    path = overview_config_store.save_overview_config(config)
    overview_config_store.activate_overview_config(config, path=path)
    return overview_payload()


@app.put("/api/overview/positioning")
async def save_overview_positioning(request: Request):
    body = await request.json()
    positioning = str(body.get("positioning") or "").strip()
    if positioning not in VALID_POSITIONING:
        return {"ok": False, "error": "Invalid overview positioning."}

    config = overview_config_store.OVERVIEW_CONFIG.with_positioning(positioning)
    path = overview_config_store.save_overview_config(config)
    overview_config_store.activate_overview_config(config, path=path)
    return overview_payload()


@app.get("/api/setup/status")
async def setup_status():
    return setup_status_payload()


@app.get("/api/setup/journey")
async def setup_journey():
    return {
        "ok": True,
        "onboarding": onboarding_journey_payload(),
    }


@app.get("/api/providers/proxmox/credential")
async def proxmox_credential_status():
    return {
        "ok": True,
        "provider": "proxmox",
        "credential_ref": PROXMOX_CREDENTIAL_REF,
        "status": public_proxmox_status(site_config_store.SITE_CONFIG),
    }


def _proxmox_payload(body):
    user = str(body.get("user") or "").strip()
    token_id = str(body.get("token_id") or "").strip()
    if "!" in token_id:
        full_user, parsed_token = token_id.split("!", 1)
        if full_user and parsed_token and (not user or user == full_user):
            user = full_user
            token_id = parsed_token
    return {
        "url": str(body.get("url") or "").strip().rstrip("/"),
        "user": user,
        "token_id": token_id,
        "token_secret": str(body.get("token_secret") or ""),
        "verify_tls": bool(body.get("verify_tls", False)),
    }


async def _activate_proxmox_credential(payload, validation):
    provider_config = {
        "url": payload["url"],
        "user": payload["user"],
        "token_id": payload["token_id"],
        "verify_tls": payload["verify_tls"],
        "credential_ref": PROXMOX_CREDENTIAL_REF,
    }

    previous_config = site_config_store.SITE_CONFIG
    previous_load = site_config_store.SITE_CONFIG_LOAD_RESULT
    previous_credential = snapshot_credential(PROXMOX_CREDENTIAL_REF)
    saved_path = None

    try:
        credential = persist_proxmox_credential(
            token_secret=payload["token_secret"],
            validation=validation,
        )
        updated = previous_config.with_provider_config(
            "proxmox",
            provider_config,
        )
        saved_path = site_config_store.save_site_config(updated)
        site_config_store.activate_site_config(updated, path=saved_path)
    except Exception:
        restore_credential_snapshot(
            PROXMOX_CREDENTIAL_REF,
            previous_credential,
        )
        if saved_path is not None:
            try:
                rollback_path = site_config_store.save_site_config(
                    previous_config,
                )
            except Exception:
                rollback_path = previous_load.path
        else:
            rollback_path = previous_load.path

        site_config_store.activate_site_config(
            previous_config,
            status=previous_load.status,
            path=rollback_path,
            mode=previous_load.mode,
        )
        return {
            "ok": False,
            "provider": "proxmox",
            "valid": True,
            "active": False,
            "status": "activation_failed",
            "error": "Proxmox credential could not be activated.",
        }

    state["pve_error"] = None
    state["pve_last_refresh"] = None
    await refresh_pve_resources()

    return {
        "ok": True,
        "provider": "proxmox",
        "valid": True,
        "active": True,
        "credential_ref": PROXMOX_CREDENTIAL_REF,
        "credential": credential,
        "config": provider_config,
        "resources": overview_metrics()["containers"],
    }


@app.post("/api/providers/proxmox/credential/validate")
async def validate_proxmox_credential(request: Request):
    body = await request.json()
    payload = _proxmox_payload(body)
    validation = await validate_proxmox_credentials(**payload)

    return {
        "ok": bool(validation.get("valid")),
        "provider": "proxmox",
        "valid": bool(validation.get("valid")),
        "status": validation.get("status"),
        "error_code": validation.get("error_code"),
        "error": validation.get("error"),
    }


@app.put("/api/providers/proxmox/credential")
async def set_proxmox_credential(request: Request):
    body = await request.json()
    payload = _proxmox_payload(body)
    validation = await validate_proxmox_credentials(**payload)

    if not validation.get("valid"):
        return {
            "ok": False,
            "provider": "proxmox",
            "valid": False,
            "status": validation.get("status"),
            "error_code": validation.get("error_code"),
            "error": validation.get("error"),
            "active": False,
        }

    return await _activate_proxmox_credential(payload, validation)


@app.post("/api/providers/proxmox/bootstrap")
async def bootstrap_proxmox(request: Request):
    body = await request.json()
    try:
        result = await bootstrap_proxmox_identity(
            url=body.get("url"),
            admin_user=body.get("admin_user"),
            admin_password=body.get("admin_password"),
            verify_tls=bool(body.get("verify_tls", False)),
        )
    except ProxmoxBootstrapError as exc:
        return {
            "ok": False,
            "provider": "proxmox",
            "active": False,
            "error_code": exc.code,
            "error": str(exc),
            "stage": exc.stage,
            "http_status": exc.http_status,
        }
    except Exception:
        return {
            "ok": False,
            "provider": "proxmox",
            "active": False,
            "error_code": "bootstrap_failed",
            "error": "The dedicated PCC identity could not be created.",
        }

    payload = {
        "url": result.url,
        "user": result.user,
        "token_id": result.token_id,
        "token_secret": result.token_secret,
        "verify_tls": result.verify_tls,
    }
    validation = {
        "valid": True,
        "status": "valid",
        "validated_at": result.validated_at,
    }
    response = await _activate_proxmox_credential(payload, validation)
    result = None
    payload["token_secret"] = None
    return response


@app.delete("/api/providers/proxmox/credential")
async def delete_proxmox_credential():
    removed = delete_credential(PROXMOX_CREDENTIAL_REF)
    updated = site_config_store.SITE_CONFIG.with_provider_config(
        "proxmox",
        {},
    )
    path = site_config_store.save_site_config(updated)
    site_config_store.activate_site_config(updated, path=path)

    state["resources"] = []
    state["pve_last_refresh"] = None
    state["pve_error"] = None

    return {
        "ok": True,
        "provider": "proxmox",
        "removed": removed,
        "credential_ref": PROXMOX_CREDENTIAL_REF,
        "status": public_proxmox_status(site_config_store.SITE_CONFIG),
    }

@app.get("/api/containers")
async def containers():
    items = []
    default_host_id = site_config_store.SITE_CONFIG.default_install_host_id
    for source in state["resources"]:
        item = dict(source)
        host = site_config_store.SITE_CONFIG.host_by_provider_vmid("docker", item.get("vmid"))
        if host:
            item["app_management"] = {
                "managed_host": True,
                "host_id": host.id,
                "policy": host.policy.mode,
                "authorization": host_authorization_summary(host),
                "install_placement_allowed": host.install_placement_allowed,
                "default_install_host": host.id == default_host_id,
            }
        else:
            item["app_management"] = {
                "managed_host": False,
                "policy": None,
                "authorization": {},
                "install_placement_allowed": False,
                "default_install_host": False,
            }
        items.append(item)
    return items


def _managed_host_resource(resource_id):
    for resource in state.get("resources") or []:
        try:
            if managed_host_resource_identity(resource) == resource_id:
                return resource
        except (TypeError, ValueError):
            continue
    return None


def _managed_host_existing_guest(resource):
    identity = managed_host_resource_identity(resource)
    return next(
        (
            host.to_legacy_docker_host()
            for host in site_config_store.SITE_CONFIG.hosts
            if host.id == identity and host.credential_refs.get("ssh")
        ),
        None,
    )


async def _inspect_managed_host_guest(resource):
    host = _managed_host_existing_guest(resource)
    if not host:
        return {}

    from app.remote import run as remote_run
    import shlex
    storage_root = host.get("managed_storage_root") or "/srv/pcc/apps"
    quoted_storage = shlex.quote(storage_root)

    from app.managed_host_repair import inspection_command
    command = "\n".join((
        "set -eu",
        inspection_command(),
        "printf 'architecture=%s\\n' \"$(uname -m)\"",
        ". /etc/os-release; printf 'os_id=%s\\n' \"${ID:-unknown}\"; printf 'os_version=%s\\n' \"${VERSION_ID:-unknown}\"",
        "command -v docker >/dev/null 2>&1 && printf 'docker=yes\\n' || printf 'docker=no\\n'",
        "docker compose version >/dev/null 2>&1 && printf 'compose_v2=yes\\n' || printf 'compose_v2=no\\n'",
        "test -x /usr/local/sbin/controlcenter-install && test -x /usr/local/sbin/controlcenter-compose && printf 'lifecycle_wrapper=yes\\n' || printf 'lifecycle_wrapper=no\\n'",
        "sudo -n /usr/local/sbin/controlcenter-install host-ready >/dev/null 2>&1 && printf 'permissions_ready=yes\\n' || printf 'permissions_ready=no\\n'",
        f"test -d {quoted_storage} && printf 'storage_ready=yes\\n' || printf 'storage_ready=no\\n'",
        f"df -PB1 {quoted_storage} 2>/dev/null | awk 'NR==2 {{print \"free_bytes=\"$4}}'",
    ))
    try:
        output = await asyncio.to_thread(remote_run, host, command, 20)
    except Exception:
        return {}

    values = {}
    for line in str(output or "").splitlines():
        key, separator, value = line.partition("=")
        if separator:
            values[key.strip()] = value.strip()
    return {
        "accessible": True,
        "restricted_access": True,
        "update_permissions": values.get("update_permissions"),
        "architecture": values.get("architecture"),
        "os_id": values.get("os_id"),
        "os_version": values.get("os_version"),
        "docker": values.get("docker") == "yes",
        "compose_v2": values.get("compose_v2") == "yes",
        "lifecycle_wrapper": values.get("lifecycle_wrapper") == "yes",
        "permissions_ready": values.get("permissions_ready") == "yes",
        "storage_ready": values.get("storage_ready") == "yes",
        "free_bytes": int(values["free_bytes"])
        if str(values.get("free_bytes") or "").isdigit()
        else None,
        "storage_root": host.get("managed_storage_root"),
    }


async def _managed_host_preflight_payload(resource, transient_access=None):
    pve_config = {}
    config_error = None
    try:
        pve_config = await pve_get(
            f"/nodes/{resource.get('node')}/{resource.get('type')}/{resource.get('vmid')}/config"
        )
    except Exception as exc:
        config_error = type(exc).__name__

    permission_path = f"/vms/{resource.get('vmid')}"
    effective_privileges = []
    try:
        permissions = await pve_get(
            "/access/permissions",
            params={"path": permission_path},
        )
        effective_privileges = list(
            permissions.get(permission_path)
            or permissions.get("/")
            or []
        )
    except Exception:
        pass

    suggested_addresses = []
    if resource.get("type") == "lxc":
        try:
            interfaces = await pve_get(
                f"/nodes/{resource.get('node')}/lxc/{resource.get('vmid')}/interfaces"
            )
            suggested_addresses = suggested_ssh_addresses(pve_config, interfaces)
        except Exception:
            pass

    guest = await _inspect_managed_host_guest(resource)
    access = dict(transient_access or {})
    host_key = None
    if access.get("address"):
        from app.managed_host_ssh import (
            ManagedHostSshError,
            inspect_with_password,
            scan_host_key,
        )
        try:
            resource_id = managed_host_resource_identity(resource)
            bootstrap = None
            if access.get("bootstrap_id"):
                bootstrap = _managed_host_bootstrap(resource_id, access, strict=True)
            scan = await asyncio.to_thread(
                scan_host_key,
                access.get("address"),
                access.get("port") or 22,
            )
            host_key = {"fingerprints": scan["fingerprints"]}
            _remember_managed_host_key(
                resource_id,
                access.get("address"),
                access.get("port") or 22,
                scan,
            )
            if bootstrap:
                from app.managed_host_ssh import inspect_with_private_key
                if bootstrap["host_key_fingerprint"] not in scan["fingerprints"]:
                    raise ManagedHostSshError("La fingerprint SSH no coincideix amb la confirmada.")
                guest = await asyncio.to_thread(
                    inspect_with_private_key,
                    access,
                    bootstrap["private_key"],
                    scan["records"],
                    user="pcc-bootstrap",
                )
            elif access.get("password"):
                guest = await asyncio.to_thread(inspect_with_password, access)
        except ManagedHostSshError as exc:
            guest = {"inspection_error": str(exc)}
    result = build_managed_host_preflight(
        resource,
        site_config_store.SITE_CONFIG,
        guest=guest,
        pve_config=pve_config,
        provider_capabilities={
            "configure_lxc_features": "VM.Config.Options" in effective_privileges,
            "power_management": "VM.PowerMgmt" in effective_privileges,
            "qemu_guest_exec": "VM.GuestAgent.Unrestricted" in effective_privileges,
        },
    )
    result["proxmox_config_inspected"] = config_error is None
    result["proxmox_config_error"] = config_error
    result["host_key"] = host_key
    result["guest_inspection_error"] = guest.get("inspection_error")
    result["provider_capabilities"] = {
        "configure_lxc_features": "VM.Config.Options" in effective_privileges,
        "power_management": "VM.PowerMgmt" in effective_privileges,
        "qemu_guest_exec": "VM.GuestAgent.Unrestricted" in effective_privileges,
    }
    result["suggested_addresses"] = suggested_addresses
    return result


def _managed_host_restart_guidance(preflight, restart):
    preflight["next_action"] = {
        "id": "restart_required",
        "title": f"Cal reiniciar {restart['name']}",
        "detail": "Les features ja estan configurades. Ara cal reiniciar el contenidor perquè siguin efectives.",
        "primary_label": (
            "Reiniciar i continuar"
            if restart["mode"] == "automatic"
            else "Ja he reiniciat el contenidor · Verificar i continuar"
        ),
        "tone": "attention",
        "actor": "user",
        "restart": restart,
    }
    return preflight


@app.get("/api/managed-app-hosts/candidates")
async def managed_app_host_candidates():
    candidates = build_managed_host_candidates(
        state.get("resources") or [],
        site_config_store.SITE_CONFIG,
    )
    return {
        "ok": True,
        "candidates": candidates,
        "recommended": next(
            (item["id"] for item in candidates if item.get("recommended")),
            None,
        ),
    }


@app.post("/api/managed-app-hosts/bootstrap-guidance")
async def managed_app_host_bootstrap_guidance(request: Request):
    body = await request.json()
    resource_id = str(body.get("resource_id") or "")
    resource = _managed_host_resource(resource_id)
    if not resource or resource.get("type") != "lxc":
        return {"ok": False, "error": "El bootstrap assistit només està disponible per LXC."}
    candidate = next(
        (
            item for item in build_managed_host_candidates(
                state.get("resources") or [],
                site_config_store.SITE_CONFIG,
            )
            if item.get("id") == resource_id
        ),
        None,
    )
    if not candidate or not candidate.get("selectable"):
        return {"ok": False, "error": "La policy del recurs no permet preparar-lo."}

    from app.managed_host_runtime import generate_ssh_keypair, lxc_bootstrap_command
    address = str(body.get("address") or "").strip()
    port = int(body.get("port") or 22)
    if not address:
        return {
            "ok": False,
            "error": "Cal seleccionar o indicar una adreça SSH abans de generar l'accés.",
        }
    from app.managed_host_ssh import ManagedHostSshError, scan_host_key
    try:
        scan = await asyncio.to_thread(scan_host_key, address, port)
    except ManagedHostSshError as exc:
        return {
            "ok": False,
            "error": f"No s'ha pogut fixar la host key SSH abans de generar l'accés: {exc}",
        }
    host_key_fingerprint = (
        scan.get("fingerprints", [None])[0]
        if scan.get("fingerprints")
        else None
    )
    if not host_key_fingerprint:
        return {"ok": False, "error": "No s'ha pogut fixar la fingerprint SSH."}
    _remember_managed_host_key(resource_id, address, port, scan)
    private_key, public_key = await asyncio.to_thread(generate_ssh_keypair)
    for expired_id, expired in list(managed_host_bootstraps.items()):
        if expired.get("expires_at", 0) <= int(time.time()):
            managed_host_bootstraps.pop(expired_id, None)
    bootstrap_id = "bootstrap-" + os.urandom(12).hex()
    expires_at = int(time.time()) + 30 * 60
    managed_host_bootstraps[bootstrap_id] = {
        "resource_id": resource_id,
        "private_key": private_key,
        "public_key": public_key,
        "expires_at": expires_at,
        "address": _managed_host_ssh_identity(address, port)[0],
        "port": port,
        "host_key_records": scan["records"],
        "host_key_fingerprint": host_key_fingerprint,
    }
    return {
        "ok": True,
        "bootstrap": {
            "id": bootstrap_id,
            "expires_at": expires_at,
            "node": resource.get("node"),
            "command": lxc_bootstrap_command(resource.get("vmid"), public_key),
            "address": address,
            "port": port,
            "host_key_fingerprint": host_key_fingerprint,
            "purpose": (
                "Crea un usuari temporal pcc-bootstrap amb una clau efímera i "
                "sudo limitat a l'script de preparació. PCC l'elimina en acabar."
            ),
        },
    }


@app.post("/api/managed-app-hosts/bootstrap-guidance-batch")
async def managed_app_host_bootstrap_guidance_batch(request: Request):
    body = await request.json()
    resource_ids = [str(value or "").strip() for value in (body.get("resource_ids") or [])]
    resource_ids = list(dict.fromkeys(value for value in resource_ids if value))
    if not resource_ids:
        return {"ok": False, "error": "Cal seleccionar almenys un host."}

    candidates = {
        item.get("id"): item
        for item in build_managed_host_candidates(
            state.get("resources") or [], site_config_store.SITE_CONFIG
        )
    }
    from app.managed_host_runtime import generate_ssh_keypair, lxc_bootstrap_command
    from app.managed_host_ssh import ManagedHostSshError, scan_host_key

    entries = []
    commands = []
    now = int(time.time())
    for resource_id in resource_ids:
        resource = _managed_host_resource(resource_id)
        candidate = candidates.get(resource_id)
        if not resource or resource.get("type") != "lxc" or not candidate or not candidate.get("selectable"):
            entries.append({"resource_id": resource_id, "ok": False, "error": "Host no preparable o ja managed."})
            continue
        try:
            pve_config = await pve_get(
                f"/nodes/{resource.get('node')}/lxc/{resource.get('vmid')}/config"
            )
            interfaces = await pve_get(
                f"/nodes/{resource.get('node')}/lxc/{resource.get('vmid')}/interfaces"
            )
            addresses = suggested_ssh_addresses(pve_config, interfaces)
            if not addresses:
                raise ManagedHostSshError("No s'ha trobat cap adreça SSH usable.")
            address = addresses[0]
            port = 22
            scan = await asyncio.to_thread(scan_host_key, address, port)
            fingerprint = scan.get("fingerprints", [None])[0] if scan.get("fingerprints") else None
            if not fingerprint:
                raise ManagedHostSshError("No s'ha pogut fixar la fingerprint SSH.")
            _remember_managed_host_key(resource_id, address, port, scan)
            private_key, public_key = await asyncio.to_thread(generate_ssh_keypair)
            bootstrap_id = "bootstrap-" + os.urandom(12).hex()
            expires_at = now + 30 * 60
            managed_host_bootstraps[bootstrap_id] = {
                "resource_id": resource_id,
                "private_key": private_key,
                "public_key": public_key,
                "expires_at": expires_at,
                "address": _managed_host_ssh_identity(address, port)[0],
                "port": port,
                "host_key_records": scan["records"],
                "host_key_fingerprint": fingerprint,
            }
            guest_command = lxc_bootstrap_command(resource.get("vmid"), public_key)
            name = resource.get("name") or f"CT{resource.get('vmid')}"
            commands.append(
                f"printf '\\n== CT{int(resource.get('vmid'))} {name} ==\\n'\n"
                f"if (\n{guest_command}\n); then\n"
                f"  printf 'OK CT{int(resource.get('vmid'))} {name}\\n'\n"
                "else\n"
                f"  printf 'ERROR CT{int(resource.get('vmid'))} {name}\\n' >&2\n"
                "  pcc_batch_failures=$((pcc_batch_failures+1))\n"
                "fi"
            )
            entries.append({
                "resource_id": resource_id, "ok": True, "id": bootstrap_id,
                "expires_at": expires_at, "node": resource.get("node"),
                "address": address, "port": port,
                "host_key_fingerprint": fingerprint,
                "name": name,
            })
        except ManagedHostSshError as exc:
            entries.append({"resource_id": resource_id, "ok": False, "error": str(exc)})
        except Exception as exc:
            entries.append({"resource_id": resource_id, "ok": False, "error": f"{type(exc).__name__}: no s'ha pogut preparar el bootstrap."})

    usable = [entry for entry in entries if entry.get("ok")]
    if not usable:
        return {"ok": False, "error": "No s'ha pogut preparar cap bootstrap.", "entries": entries}
    command = "set -u\npcc_batch_failures=0\n" + "\n".join(commands) + (
        "\nprintf '\\nResum: %s host(s) amb error\\n' \"$pcc_batch_failures\"\n"
        "test \"$pcc_batch_failures\" -eq 0"
    )
    return {"ok": True, "batch": {"command": command, "entries": entries, "count": len(usable)}}


@app.put("/api/managed-app-hosts/policies/{resource_id:path}")
async def set_managed_app_host_policy(resource_id: str, request: Request):
    resource = _managed_host_resource(resource_id)
    if not resource:
        return {"ok": False, "error": "El recurs Proxmox no està disponible."}
    body = await request.json()
    mode = str(body.get("mode") or "").strip().lower()
    if mode not in {"managed", "limited", "readonly"}:
        return {"ok": False, "error": "Policy de gestió d'aplicacions no vàlida."}
    host = site_config_store.SITE_CONFIG.host_by_provider_vmid("docker", resource.get("vmid"))
    if not host:
        return {"ok": False, "error": "El recurs encara no és un Managed App Host."}
    if mode == "managed":
        managed = host.managed_app_host or {}
        if managed.get("readiness") != "ready" or not managed.get("validated_at"):
            return {"ok": False, "error": "Cal validar el Managed App Host abans d'activar la gestió completa."}
    from app.site_config import HostPolicy
    policy = HostPolicy(mode, reason=str(body.get("reason") or "").strip() or None)
    updated = site_config_store.SITE_CONFIG.with_host_policy(host.id, policy)
    updated = updated.with_resource_policy(resource_id, policy)
    path = site_config_store.save_site_config(updated)
    site_config_store.activate_site_config(updated, path=path)
    reload_docker_hosts()
    candidates = build_managed_host_candidates(
        state.get("resources") or [],
        site_config_store.SITE_CONFIG,
    )
    candidate = next(item for item in candidates if item["id"] == resource_id)
    # A restricted host cannot remain the default installation target.
    if mode != "managed" and site_config_store.SITE_CONFIG.default_install_host_id == host.id:
        updated = site_config_store.SITE_CONFIG.with_default_install_host(None)
        path = site_config_store.save_site_config(updated)
        site_config_store.activate_site_config(updated, path=path)
    return {"ok": True, "candidate": candidate}


@app.put("/api/managed-app-hosts/default-install-host/{resource_id:path}")
async def set_default_install_host(resource_id: str):
    resource = _managed_host_resource(resource_id)
    if not resource:
        return {"ok": False, "error": "El recurs Proxmox no està disponible."}
    host = site_config_store.SITE_CONFIG.host_by_provider_vmid("docker", resource.get("vmid"))
    if not host:
        return {"ok": False, "error": "El recurs encara no és un Managed App Host."}
    if host.policy.mode != "managed":
        return {"ok": False, "error": "Només un host amb gestió completa pot ser el destí predeterminat."}
    if not host.install_placement_allowed:
        return {"ok": False, "error": "Aquest host no disposa d'emmagatzematge gestionat per instal·lar aplicacions."}
    updated = site_config_store.SITE_CONFIG.with_default_install_host(host.id)
    path = site_config_store.save_site_config(updated)
    site_config_store.activate_site_config(updated, path=path)
    return {"ok": True, "host_id": host.id}


@app.delete("/api/managed-app-hosts/default-install-host")
async def clear_default_install_host():
    updated = site_config_store.SITE_CONFIG.with_default_install_host(None)
    path = site_config_store.save_site_config(updated)
    site_config_store.activate_site_config(updated, path=path)
    return {"ok": True}


@app.get("/api/managed-app-hosts/runtime-health/{resource_id:path}")
async def managed_app_host_runtime_health(resource_id: str, refresh: bool = False):
    resource = _managed_host_resource(resource_id)
    if not resource:
        return {"ok": False, "error": "El recurs Proxmox no està disponible."}
    host = _managed_host_existing_guest(resource)
    if not host:
        return {"ok": False, "error": "El recurs encara no és un Managed App Host."}
    from app.managed_host_runtime import parse_runtime_health, runtime_health_command, runtime_reconcile_command
    cached = managed_host_runtime_health_cache.get(resource_id)
    if cached and not refresh and time.time() - cached.get("checked_at", 0) < 60:
        return cached["payload"]
    from app.remote import run as remote_run
    try:
        output = await asyncio.to_thread(remote_run, host, runtime_health_command(), 20)
        health = parse_runtime_health(output)
    except Exception as exc:
        detail = str(exc or "").strip().replace("\n", " ")[:320]
        health = {"status": "unavailable", "current": False, "error": "No s'ha pogut verificar la gestió PCC del host.", "detail": detail or "La connexió SSH de gestió no ha retornat cap detall."}
        result = {"ok": True, "health": health}
        managed_host_runtime_health_cache[resource_id] = {"checked_at": time.time(), "payload": result}
        return result
    result = {"ok": True, "health": health}
    if not health.get("current"):
        result["reconciliation"] = {"mode": "pve_command", "command": runtime_reconcile_command(resource.get("vmid")), "changes": ["Actualitzar només els wrappers i helpers propietat de PCC.", "Revalidar la regla sudo limitada de PCC.", "Conservar Docker, Compose, aplicacions, dades i configuració del host."]}
    managed_host_runtime_health_cache[resource_id] = {"checked_at": time.time(), "payload": result}
    return result

@app.get("/api/system/attention")
async def system_attention():
    alerts = []
    resources = []
    for resource in state.get("resources") or []:
        try: identity = managed_host_resource_identity(resource)
        except (TypeError, ValueError): continue
        if _managed_host_existing_guest(resource): resources.append((identity, resource))
    async def inspect(identity, resource):
        payload = await managed_app_host_runtime_health(identity, refresh=False)
        health = payload.get("health") or {}; status = health.get("status")
        if status == "current": return None
        if status == "update_available":
            return {"id": f"managed-runtime:{identity}", "severity": "warning", "kind": "managed_host_runtime_update", "resource_id": identity, "container_id": resource.get("id") or "", "vmid": resource.get("vmid"), "host": resource.get("name") or identity, "title": "Actualització de gestió PCC disponible", "detail": f"CT{resource.get('vmid')} necessita reconciliar els components de gestió PCC.", "action": "container"}
        if status == "unavailable":
            return {"id": f"managed-runtime:{identity}", "severity": "warning", "kind": "managed_host_runtime_unavailable", "resource_id": identity, "container_id": resource.get("id") or "", "vmid": resource.get("vmid"), "host": resource.get("name") or identity, "title": "Gestió PCC no disponible", "detail": health.get("detail") or health.get("error") or "No s'ha pogut verificar el runtime del host.", "action": "container"}
        return None
    inspected = await asyncio.gather(*(inspect(identity, resource) for identity, resource in resources))
    alerts.extend(item for item in inspected if item)
    return {"ok": True, "count": len(alerts), "alerts": alerts}


@app.post("/api/managed-app-hosts/preflight")
async def managed_app_host_preflight(request: Request):
    body = await request.json()
    resource = _managed_host_resource(str(body.get("resource_id") or ""))
    if not resource:
        return {"ok": False, "error": "El recurs Proxmox ja no està disponible."}
    try:
        preflight = await _managed_host_preflight_payload(
            resource,
            body.get("temporary_access"),
        )
    except HostPolicyDeniedError as exc:
        return {"ok": False, "error": str(exc), "code": "policy_denied"}
    except ValueError as exc:
        return {"ok": False, "error": str(exc), "code": "invalid_plan"}
    pending_restart = managed_host_pending_restarts.get(preflight["resource_id"])
    if pending_restart:
        _managed_host_restart_guidance(preflight, pending_restart)
    managed_host_preflights[preflight["resource_id"]] = preflight
    return {"ok": True, "preflight": preflight}


@app.post("/api/managed-app-hosts/assisted-actions/verify")
async def verify_managed_host_assisted_action(request: Request):
    body = await request.json()
    resource_id = str(body.get("resource_id") or "")
    check_id = str(body.get("check_id") or "")
    resource = _managed_host_resource(resource_id)
    previous = managed_host_preflights.get(resource_id)
    if not resource or not previous:
        return {"ok": False, "error": "El preflight assistit ja no està disponible; repeteix-lo."}
    previous_check = next(
        (item for item in previous.get("checks") or [] if item.get("id") == check_id),
        None,
    )
    assisted = dict((previous_check or {}).get("assisted_action") or {})
    if not assisted or assisted.get("check_id") != check_id:
        return {"ok": False, "error": "El pas assistit no coincideix amb el preflight actual."}

    preflight = await _managed_host_preflight_payload(
        resource,
        body.get("temporary_access"),
    )
    current_check = next(
        (item for item in preflight.get("checks") or [] if item.get("id") == check_id),
        None,
    )
    verified = bool(current_check and current_check.get("status") == "ok")
    if not verified:
        managed_host_preflights[resource_id] = preflight
        return {
            "ok": True,
            "verified": False,
            "error": "Proxmox encara no informa de les capacitats requerides. Executa o revisa l'ordre i torna-ho a provar.",
            "preflight": preflight,
        }

    if assisted.get("restart_required"):
        baseline_uptime = int(resource.get("uptime") or 0)
        if baseline_uptime <= 0:
            try:
                baseline_status = await pve_get(
                    f"/nodes/{resource.get('node')}/{resource.get('type')}/{resource.get('vmid')}/status/current"
                )
                baseline_uptime = int(baseline_status.get("uptime") or 0)
            except Exception:
                pass
        restart = {
            "resource_id": resource_id,
            "node": resource.get("node"),
            "type": resource.get("type"),
            "vmid": int(resource.get("vmid")),
            "name": resource.get("name") or f"{resource.get('type')} {resource.get('vmid')}",
            "mode": "automatic" if assisted.get("can_restart") else "copy_paste",
            "command": f"pct reboot {int(resource.get('vmid'))}",
            "baseline_uptime": baseline_uptime,
            "requested_at": None,
        }
        managed_host_pending_restarts[resource_id] = restart
        _managed_host_restart_guidance(preflight, restart)
    managed_host_preflights[resource_id] = preflight
    return {"ok": True, "verified": True, "preflight": preflight}


@app.post("/api/managed-app-hosts/assisted-actions/restart")
async def restart_managed_host_assisted_action(request: Request):
    body = await request.json()
    resource_id = str(body.get("resource_id") or "")
    restart = managed_host_pending_restarts.get(resource_id)
    if not restart or restart.get("mode") != "automatic":
        return {"ok": False, "error": "El reinici automàtic no està disponible per a aquest pas."}
    if restart.get("requested_at"):
        return {"ok": True, "already_requested": True}
    try:
        upid = await pve_post(
            f"/nodes/{restart['node']}/{restart['type']}/{restart['vmid']}/status/reboot"
        )
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    restart["requested_at"] = int(time.time())
    return {"ok": True, "upid": upid}


@app.post("/api/managed-app-hosts/assisted-actions/restart/verify")
async def verify_managed_host_assisted_restart(request: Request):
    body = await request.json()
    resource_id = str(body.get("resource_id") or "")
    resource = _managed_host_resource(resource_id)
    restart = managed_host_pending_restarts.get(resource_id)
    if not resource:
        return {"ok": False, "error": "El recurs Proxmox ja no està disponible."}
    if not restart:
        # A restart can also reboot the PCC host itself. In that case the
        # in-memory pending-restart record is lost even though the guest has
        # restarted successfully. Recover by checking the guest directly: if
        # Proxmox reports it running and the managed-host preflight can inspect
        # it again, the restart objective has been satisfied.
        try:
            status = await pve_get(
                f"/nodes/{resource.get('node')}/{resource.get('type')}/{resource.get('vmid')}/status/current"
            )
        except Exception as exc:
            return {"ok": True, "verified": False, "error": str(exc)}
        if status.get("status") != "running":
            return {
                "ok": True,
                "verified": False,
                "error": "El contenidor encara no està running.",
            }
        preflight = await _managed_host_preflight_payload(
            resource,
            body.get("temporary_access"),
        )
        managed_host_preflights[resource_id] = preflight
        if preflight.get("guest_inspection_error") or preflight.get("summary", {}).get("deferred"):
            return {
                "ok": True,
                "verified": False,
                "phase": "guest_readiness",
                "error": "El contenidor ja torna a estar running, però SSH o la inspecció del guest encara no estan preparats.",
            }
        return {"ok": True, "verified": True, "preflight": preflight, "recovered": True}
    try:
        status = await pve_get(
            f"/nodes/{restart['node']}/{restart['type']}/{restart['vmid']}/status/current"
        )
    except Exception as exc:
        return {"ok": True, "verified": False, "error": str(exc)}
    uptime = int(status.get("uptime") or 0)
    baseline = int(restart.get("baseline_uptime") or 0)
    requested_at = int(restart.get("requested_at") or 0)
    recently_restarted = (
        status.get("status") == "running"
        and (
            (baseline > 0 and uptime < baseline)
            or (requested_at > 0 and uptime < max(300, int(time.time()) - requested_at + 120))
        )
    )
    if not recently_restarted:
        return {
            "ok": True,
            "verified": False,
            "error": "El reinici encara no s'ha completat. Espera que el contenidor torni a estar running i torna-ho a provar.",
        }
    preflight = await _managed_host_preflight_payload(
        resource,
        body.get("temporary_access"),
    )
    if preflight.get("guest_inspection_error") or preflight.get("summary", {}).get("deferred"):
        managed_host_preflights[resource_id] = preflight
        return {
            "ok": True,
            "verified": False,
            "phase": "guest_readiness",
            "error": "El contenidor ja torna a estar running, però SSH o la inspecció del guest encara no estan preparats.",
        }
    managed_host_pending_restarts.pop(resource_id, None)
    managed_host_preflights[resource_id] = preflight
    return {"ok": True, "verified": True, "preflight": preflight}


@app.post("/api/managed-app-hosts/plan")
async def managed_app_host_plan(request: Request):
    body = await request.json()
    resource = _managed_host_resource(str(body.get("resource_id") or ""))
    if not resource:
        return {"ok": False, "error": "El recurs Proxmox ja no està disponible."}
    try:
        resource_id = managed_host_resource_identity(resource)
        preflight = managed_host_preflights.get(resource_id)
        if managed_host_pending_restarts.get(resource_id):
            return {
                "ok": False,
                "error": "Cal completar i verificar el reinici pendent abans de revisar el pla.",
            }
        if not preflight:
            preflight = await _managed_host_preflight_payload(
                resource,
                body.get("temporary_access"),
            )
        plan = build_preparation_plan(
            preflight,
            address=body.get("address"),
            port=body.get("port") or 22,
            storage_root=body.get("storage_root"),
        )
    except HostPolicyDeniedError as exc:
        return {"ok": False, "error": str(exc), "code": "policy_denied"}
    except ValueError as exc:
        return {"ok": False, "error": str(exc), "code": "invalid_plan"}
    managed_host_plans[plan["plan_id"]] = plan
    return {"ok": True, "preflight": preflight, "plan": plan}


def _public_managed_host_session(session):
    allowed = {
        "id", "status", "phase", "created_at", "updated_at", "completed_at",
        "resource_id", "progress", "error", "postflight", "host", "rollback",
    }
    return {key: value for key, value in session.items() if key in allowed}


@app.post("/api/managed-app-hosts/preparation-sessions")
async def create_managed_host_preparation_session(request: Request):
    body = await request.json()
    resource_id = str(body.get("resource_id") or "")
    resource = _managed_host_resource(resource_id)
    plan = managed_host_plans.get(str(body.get("plan_id") or ""))
    access = dict(body.get("temporary_access") or {})
    confirmation = str(body.get("confirmation") or "")
    if not resource or not plan or plan.get("resource_id") != resource_id:
        return {"ok": False, "error": "El pla ha caducat; repeteix el preflight."}
    if _managed_host_ssh_identity(access.get("address"), access.get("port")) != _managed_host_ssh_identity(
        plan.get("address"),
        plan.get("port"),
    ):
        return {
            "ok": False,
            "error": "L'adreça o el port SSH no coincideixen amb el pla confirmat; repeteix el preflight.",
        }
    bootstrap = _managed_host_bootstrap(resource_id, access)
    bootstrap_valid = bool(bootstrap)
    if not access.get("password") and not bootstrap_valid:
        return {
            "ok": False,
            "error": (
                "Cal un accés temporal vàlid per a aquesta mateixa adreça i fingerprint; "
                "genera instruccions noves."
            ),
        }

    try:
        assert_preparation_authorized(
            resource,
            site_config_store.SITE_CONFIG,
            plan,
            confirmation,
        )
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

    from app.managed_host_prepare import new_progress, run_preparation
    from app.managed_host_runtime import (
        apply_preparation,
        apply_preparation_with_private_key,
        cleanup_bootstrap_with_private_key,
        generate_ssh_keypair,
        rollback_preparation,
        rollback_preparation_with_bootstrap_key,
        rollback_preparation_with_private_key,
        verify_runtime_with_private_key,
    )
    from app.managed_host_ssh import inspect_with_private_key
    from app.managed_app_hosts import managed_site_host

    private_key, public_key = await asyncio.to_thread(generate_ssh_keypair)
    remembered_host_key = _managed_host_key(
        resource_id,
        access.get("address"),
        access.get("port"),
    )
    if not remembered_host_key:
        return {
            "ok": False,
            "error": "La host key SSH d'aquesta adreça ja no està disponible; repeteix el preflight.",
        }
    if access.get("host_key_fingerprint") not in remembered_host_key.get("fingerprints", ()):
        return {
            "ok": False,
            "error": "La fingerprint SSH no coincideix amb la confirmada per aquesta adreça.",
        }
    host_key_records = remembered_host_key["records"]

    now = int(time.time())
    session_id = f"managed-host-{time.strftime('%Y%m%d-%H%M%S', time.localtime())}-{os.urandom(4).hex()}"
    session = {
        "id": session_id,
        "status": "created",
        "phase": "authorize",
        "created_at": now,
        "updated_at": now,
        "completed_at": None,
        "resource_id": resource_id,
        "progress": new_progress(),
        "error": None,
    }
    managed_host_sessions[session_id] = session
    from app.managed_host_sessions import save_session as save_managed_host_session
    save_managed_host_session(_public_managed_host_session(session))
    storage_root = plan.get("storage_root")
    adopt_existing_runtime = plan.get("mode") == "adopt_existing_runtime"
    guest_preparation_attempted = False
    guest_preparation_completed = False
    applied_pve = []
    pve_restarted = False
    credential_ref = make_secret_ref(
        "ssh",
        "managed-" + __import__("hashlib").sha256(resource_id.encode()).hexdigest()[:16],
    )

    async def on_change(changed):
        managed_host_sessions[session_id] = changed
        save_managed_host_session(_public_managed_host_session(changed))
        if changed.get("status") in {"completed", "failed"} and access.get("bootstrap_id"):
            managed_host_bootstraps.pop(access.get("bootstrap_id"), None)

    async def apply_action(action):
        nonlocal guest_preparation_attempted, guest_preparation_completed, pve_restarted
        action_spec = dict(action.get("action") or {})
        if action_spec.get("type") == "proxmox_lxc_features":
            node = resource.get("node")
            vmid = resource.get("vmid")
            await pve_put(
                f"/nodes/{node}/lxc/{vmid}/config",
                {
                    "features": action_spec.get("after"),
                    "digest": action_spec.get("digest"),
                },
            )
            applied_pve.append(action_spec)
            if action_spec.get("restart_required"):
                upid = await pve_post(
                    f"/nodes/{node}/lxc/{vmid}/status/reboot",
                    {"timeout": 60},
                )
                await pve_wait_task(node, upid, timeout_seconds=120)
                pve_restarted = True
            return True
        if guest_preparation_completed:
            return False
        if pve_restarted:
            from app.managed_host_ssh import ManagedHostSshError, scan_host_key
            expected_records = {
                line.strip() for line in str(host_key_records or "").splitlines()
                if line.strip()
            }
            last_error = None
            for _attempt in range(20):
                try:
                    scanned = await asyncio.to_thread(
                        scan_host_key,
                        access.get("address"),
                        access.get("port") or 22,
                    )
                    actual_records = {
                        line.strip() for line in scanned["records"].splitlines()
                        if line.strip()
                    }
                    if not expected_records.intersection(actual_records):
                        raise ManagedHostSshError(
                            "La host key SSH ha canviat després del reinici."
                        )
                    break
                except ManagedHostSshError as exc:
                    last_error = exc
                    await asyncio.sleep(3)
            else:
                raise last_error or RuntimeError("El guest no ha tornat a estar disponible.")
        if bootstrap_valid:
            guest_preparation_attempted = True
            preparation_args = (
                apply_preparation_with_private_key,
                access,
                bootstrap["private_key"],
                host_key_records,
                public_key,
                storage_root,
            )
            if adopt_existing_runtime:
                await asyncio.to_thread(*preparation_args, adopt_existing_runtime=True)
            else:
                await asyncio.to_thread(*preparation_args)
            guest_preparation_completed = True
            _set_phase = __import__(
                "app.managed_host_prepare",
                fromlist=["_set_phase"],
            )._set_phase
            _set_phase(
                session,
                "runtime",
                "completed",
                "Runtime PCC preparat",
            )
            _set_phase(
                session,
                "cleanup",
                "running",
                "Retirant l'accés temporal pcc-bootstrap",
            )
            await on_change(session)
            await asyncio.to_thread(
                cleanup_bootstrap_with_private_key,
                access,
                private_key,
                host_key_records,
            )
            _set_phase(
                session,
                "cleanup",
                "completed",
                "Accés temporal retirat",
            )
            await on_change(session)
        else:
            guest_preparation_attempted = True
            preparation_args = (apply_preparation, access, public_key, storage_root)
            if adopt_existing_runtime:
                await asyncio.to_thread(*preparation_args, adopt_existing_runtime=True)
            else:
                await asyncio.to_thread(*preparation_args)
            guest_preparation_completed = True
        return True

    async def validate():
        guest = await asyncio.to_thread(
            inspect_with_private_key,
            {**access, "storage_root": storage_root},
            private_key,
            host_key_records,
        )
        runtime_health = await asyncio.to_thread(
            verify_runtime_with_private_key,
            access,
            private_key,
            host_key_records,
        )
        if not runtime_health.get("current"):
            raise PreparationBlockedError(
                "El runtime PCC instal·lat no coincideix amb el runtime canònic d'aquesta versió."
            )
        pve_config = await pve_get(
            f"/nodes/{resource.get('node')}/{resource.get('type')}/{resource.get('vmid')}/config"
        )
        postflight = build_managed_host_preflight(
            resource,
            site_config_store.SITE_CONFIG,
            guest=guest,
            pve_config=pve_config,
        )
        postflight["runtime_health"] = runtime_health
        return postflight

    async def register(postflight):
        previous_config = site_config_store.SITE_CONFIG
        previous_load = site_config_store.SITE_CONFIG_LOAD_RESULT
        set_credential(
            credential_ref,
            {"private_key": private_key},
            kind="ssh-private-key",
            label=f"Managed App Host {resource_id}",
            validation_status="valid",
            validated_at=int(time.time()),
        )
        host = managed_site_host(
            resource,
            postflight,
            address=access.get("address"),
            port=access.get("port") or 22,
            credential_ref=credential_ref,
            host_key_records=host_key_records,
            storage_root=storage_root,
        )
        try:
            updated = previous_config.with_host(host)
            path = site_config_store.save_site_config(updated)
            site_config_store.activate_site_config(updated, path=path)
            reload_docker_hosts()
        except Exception:
            delete_credential(credential_ref)
            rollback_path = site_config_store.save_site_config(previous_config)
            site_config_store.activate_site_config(
                previous_config,
                status=previous_load.status,
                path=rollback_path,
                mode=previous_load.mode,
            )
            reload_docker_hosts()
            raise
        try:
            await refresh_host(host.to_legacy_docker_host())
        except Exception:
            pass
        managed_host_runtime_health_cache.pop(resource_id, None)
        return {
            "id": host.id,
            "display_name": host.display_name,
            "policy": host.policy.mode,
            "readiness": host.managed_app_host.get("readiness"),
        }

    async def rollback(_applied):
        delete_credential(credential_ref)
        errors = []
        try:
            if guest_preparation_attempted:
                if bootstrap_valid:
                    if guest_preparation_completed:
                        await asyncio.to_thread(
                            rollback_preparation_with_private_key,
                            access,
                            private_key,
                            host_key_records,
                            public_key,
                            storage_root,
                        )
                    else:
                        await asyncio.to_thread(
                            rollback_preparation_with_bootstrap_key,
                            access,
                            bootstrap["private_key"],
                            host_key_records,
                            public_key,
                            storage_root,
                        )
                else:
                    await asyncio.to_thread(
                        rollback_preparation,
                        access,
                        public_key,
                        storage_root,
                    )
        except Exception:
            errors.append("Retira la clau PCC, wrappers i sudoers segons el pla mostrat.")
        for action_spec in reversed(applied_pve):
            try:
                node = resource.get("node")
                vmid = resource.get("vmid")
                current = await pve_get(f"/nodes/{node}/lxc/{vmid}/config")
                if str(current.get("features") or "") != str(action_spec.get("after") or ""):
                    raise RuntimeError("LXC features changed after the PCC plan.")
                restore = (
                    {"features": action_spec.get("before")}
                    if action_spec.get("before")
                    else {"delete": "features"}
                )
                if current.get("digest"):
                    restore["digest"] = current.get("digest")
                await pve_put(
                    f"/nodes/{node}/lxc/{vmid}/config",
                    restore,
                )
                if action_spec.get("restart_required"):
                    upid = await pve_post(
                        f"/nodes/{node}/lxc/{vmid}/status/reboot",
                        {"timeout": 60},
                    )
                    await pve_wait_task(node, upid, timeout_seconds=120)
            except Exception:
                errors.append("Restaura manualment les features LXC anteriors mostrades al pla.")
        return {
            "ok": not errors,
            "changed": bool(guest_preparation_attempted or applied_pve),
            "manual_action": " ".join(errors) if errors else None,
        }

    asyncio.create_task(run_preparation(
        session,
        resource=resource,
        site_config=site_config_store.SITE_CONFIG,
        plan=plan,
        confirmation=confirmation,
        apply_action=apply_action,
        validate=validate,
        register=register,
        rollback=rollback,
        on_change=on_change,
    ))
    return {
        "ok": True,
        "session_id": session_id,
        "session": _public_managed_host_session(session),
    }


@app.get("/api/managed-app-hosts/preparation-sessions/{session_id}")
async def get_managed_host_preparation_session(session_id: str):
    session = managed_host_sessions.get(session_id)
    if not session:
        from app.managed_host_sessions import load_session as load_managed_host_session
        session = load_managed_host_session(session_id)
    if not session:
        return {"ok": False, "error": "Sessió de preparació no trobada."}
    return {"ok": True, "session": _public_managed_host_session(session)}

@app.get("/api/resources/{resource_type}/{vmid}")
async def resource_status(resource_type: str, vmid: int):
    if resource_type not in {"qemu", "lxc"}:
        return {"ok": False, "error": "Invalid resource type"}

    pve = proxmox_status()
    if not pve.get("available"):
        return {
            "ok": False,
            "status": pve.get("status"),
            "provider": "proxmox",
            "error": "Proxmox no està disponible",
        }

    try:
        resources = await pve_get("/cluster/resources?type=vm")

        r = next(
            (
                x for x in resources
                if x.get("type") == resource_type
                and int(x.get("vmid", -1)) == vmid
            ),
            None
        )

        if not r:
            return {"ok": False, "error": "Resource not found"}

        live = normalize_resource(r)

        # Sincronitza la cache amb l'estat LIVE que acabem
        # d'obtenir de PVE. Evita que un refresh posterior
        # torni a pintar temporalment un estat antic.
        for i, cached in enumerate(state.get("resources", [])):
            if (
                cached.get("type") == resource_type
                and int(cached.get("vmid", -1)) == vmid
            ):
                state["resources"][i] = live
                break

        return live

    except Exception as e:
        return {"ok": False, "error": str(e)}

@app.post("/api/resources/{resource_type}/{vmid}/{action}")
async def resource_power(resource_type: str, vmid: int, action: str):
    allowed_types = {"qemu", "lxc"}
    allowed_actions = {"start", "shutdown", "reboot", "stop"}

    if resource_type not in allowed_types:
        return {
            "ok": False,
            "error": "Invalid resource type"
        }

    if action not in allowed_actions:
        return {
            "ok": False,
            "error": "Invalid power action"
        }

    pve = proxmox_status()
    if not pve.get("available"):
        return {
            "ok": False,
            "status": pve.get("status"),
            "provider": "proxmox",
            "error": "Proxmox no està disponible",
        }

    resources = state.get("resources", [])

    resource = next(
        (
            r for r in resources
            if int(r.get("vmid", -1)) == vmid
            and r.get("type") == resource_type
        ),
        None
    )

    if not resource:
        return {
            "ok": False,
            "error": "Resource not found"
        }

    node = resource.get("node")

    if not node:
        return {
            "ok": False,
            "error": "Resource node unavailable"
        }

    try:
        upid = await pve_post(
            f"/nodes/{node}/{resource_type}/{vmid}/status/{action}"
        )
    except Exception as exc:
        return {
            "ok": False,
            "provider": "proxmox",
            "status": "unavailable",
            "error": str(exc),
        }

    return {
        "ok": True,
        "vmid": vmid,
        "type": resource_type,
        "action": action,
        "upid": upid
    }

@app.get("/api/apps")
async def apps():
    from app.app_icon_store import load_app_icon

    items=[]

    for source in state["apps"]:
        item=dict(source)
        item["custom_icon"]=load_app_icon(
            item.get("ct"),
            item.get("name"),
        )
        item["authorization"]=_app_authorization(item.get("ct"))
        items.append(item)

    return {
        "apps": items,
        "hosts": state["hosts"],
        "last_refresh": state["last_refresh"],
        "providers": provider_statuses(),
        "features": feature_statuses(),
    }


@app.put("/api/apps/{ct}/{name}/icon")
async def set_app_icon(ct: int, name: str, request: Request):
    from app.app_icon_store import save_app_icon

    item=find_app(ct,name)
    if not item:
        return {
            "ok": False,
            "error": "Aplicació no trobada",
        }

    body=await request.json()
    icon=str(body.get("icon") or "").strip()

    save_app_icon(ct,name,icon)

    return {
        "ok": True,
        "icon": icon,
    }


@app.delete("/api/apps/{ct}/{name}/icon")
async def reset_app_icon(ct: int, name: str):
    from app.app_icon_store import delete_app_icon

    item=find_app(ct,name)
    if not item:
        return {
            "ok": False,
            "error": "Aplicació no trobada",
        }

    delete_app_icon(ct,name)

    return {
        "ok": True,
    }


def find_app(ct, name):
    for item in state["apps"]:
        if item["ct"] == ct and item["name"] == name:
            return item
    return None

def standalone_container_action(item, action):
    import shlex

    if action not in ("start", "stop", "restart"):
        raise RuntimeError("Invalid action")
    components = item.get("components") or []
    name = item.get("deployment_name")
    if (item.get("deployment_type") != "standalone" or not name
            or len(components) != 1 or components[0].get("name") != name):
        raise RuntimeError("Invalid standalone application identity")
    host = next((h for h in DOCKER_HOSTS if h["ct"] == item["ct"]), None)
    if not host:
        raise RuntimeError("Unknown host")
    if host.get("managed_app_host"):
        # The restricted managed-host wrapper must explicitly support this
        # operation; never bypass it using unrestricted Docker commands.
        from app.remote import run as remote_run
        return remote_run(
            host,
            "sudo -n /usr/local/sbin/controlcenter-install "
            f"container-action {shlex.quote(name)} {shlex.quote(action)}",
            90,
        )
    # Resolve the exact name to an immutable container ID. Reject a container
    # that has since become a Compose member rather than acting on stale data.
    return _legacy_docker_remote(
        host,
        f"target={shlex.quote(name)}; "
        "id=$(docker container inspect --format '{{.Id}}' -- \"$target\") && "
        "actual=$(docker container inspect --format '{{.Name}}' \"$id\") && "
        "project=$(docker container inspect --format "
        "'{{if .Config.Labels}}{{index .Config.Labels \"com.docker.compose.project\"}}{{end}}' \"$id\") && "
        '[ "$actual" = "/$target" ] && [ -z "$project" ] && '
        f"docker {action} \"$id\"",
        90,
    )


def restart_compose_app(item):
    if item.get("deployment_type") == "standalone":
        return standalone_container_action(item, "restart")
    compose_dir = item.get("compose_dir", "")
    ct = item["ct"]

    if not compose_dir:
        raise RuntimeError("Compose directory unavailable")

    host = next(
        (h for h in DOCKER_HOSTS if h["ct"] == ct),
        None
    )

    if not host:
        raise RuntimeError("Unknown host")

    import shlex
    if host.get("managed_app_host"):
        from app.remote import run as remote_run
        return remote_run(
            host,
            "sudo -n /usr/local/sbin/controlcenter-install "
            f"compose-restart {shlex.quote(item.get('deployment_name') or item['name'])}",
            60,
        )
    return _legacy_docker_remote(
        host,
        f"cd {shlex.quote(compose_dir)} && docker compose restart",
        60,
    )


def docker_live_app_status(item):
    import json

    ct = item["ct"]
    host = next(
        (h for h in DOCKER_HOSTS if h["ct"] == ct),
        None
    )

    if not host:
        raise RuntimeError("Unknown host")

    names = [
        c.get("name")
        for c in item.get("components", [])
        if c.get("name")
    ]

    if not names:
        raise RuntimeError("No application components")

    import shlex
    if host.get("managed_app_host"):
        from app.remote import run as remote_run
        output = remote_run(
            host,
            "sudo -n /usr/local/sbin/controlcenter-install inspect app "
            + " ".join(shlex.quote(name) for name in names),
            15,
        )
    else:
        output = _legacy_docker_remote(
            host,
            "docker inspect --format '{{json .}}' "
            + " ".join(shlex.quote(name) for name in names),
            10,
        )

    inspected = {}

    for line in output.splitlines():
        line = line.strip()
        if not line:
            continue

        obj = json.loads(line)
        cname = obj.get("Name", "").lstrip("/")
        inspected[cname] = obj

    live = dict(item)
    components = []

    total_memory = 0
    all_running = True

    for old in item.get("components", []):
        component = dict(old)
        obj = inspected.get(component.get("name"))

        if obj:
            state = obj.get("State", {})
            running = bool(state.get("Running"))

            component["state"] = (
                "running" if running
                else state.get("Status", "stopped")
            )

            component["status"] = state.get("Status", "")

            health = state.get("Health", {})
            component["health"] = health.get("Status", "")
            bindings = obj.get("NetworkSettings", {}).get("Ports") or {}
            component["ports"] = ", ".join(sorted({
                f"{binding['HostPort']}->{target}"
                for target, published in bindings.items()
                for binding in (published or [])
                if binding.get("HostPort")
            }))

            if not component_health(component["state"], component["health"]):
                all_running = False
        else:
            component["state"] = "stopped"
            component["status"] = "not found"
            component["health"] = ""
            component["ports"] = ""
            all_running = False

        components.append(component)

    live["components"] = components
    live["healthy"] = all_running

    return live


@app.get("/api/apps/{ct}/{name}")
async def live_app_status(ct: int, name: str):
    item = find_app(ct, name)

    if not item:
        return {
            "ok": False,
            "error": "Application not found"
        }

    try:
        _assert_app_operation(ct, "status")
    except HostOperationDeniedError as exc:
        return _policy_denied_response(exc)

    try:
        live = await asyncio.to_thread(
            docker_live_app_status,
            item
        )
        live["authorization"] = _app_authorization(ct)

        # Sincronitza també la cache global.
        for i, cached in enumerate(state.get("apps", [])):
            if (
                cached.get("ct") == ct
                and cached.get("name") == name
            ):
                state["apps"][i] = live
                break

        return live

    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc)
        }


def _deep_merge(base, overlay):
    if not isinstance(base, dict):
        base = {}

    result = dict(base)

    for key, value in (overlay or {}).items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value

    return result


def _build_render_values(artifacts, resolved):
    import yaml

    ix_file = (artifacts.get("files") or {}).get("ix_values_yaml") or {}
    raw = ix_file.get("content") if ix_file.get("available") else None

    ix_values = yaml.safe_load(raw) if raw else {}

    if ix_values is None:
        ix_values = {}

    if not isinstance(ix_values, dict):
        raise ValueError("ix_values.yaml no conté un objecte vàlid")

    values = _deep_merge(
        ix_values,
        resolved.get("values") or {},
    )

    automatic = resolved.get("automatic") or {}
    managed_storage = automatic.get("managed_storage") or []

    ix_volumes = {}

    for item in managed_storage:
        dataset_name = str(item.get("dataset_name") or "").strip()
        host_path = str(item.get("host_path") or "").strip()

        if dataset_name and host_path:
            ix_volumes[dataset_name] = host_path

    values["ix_volumes"] = ix_volumes

    return values


async def _render_install_bundle(bundle, values):
    transport = httpx.AsyncHTTPTransport(
        uds="/run/renderer/renderer.sock"
    )
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://renderer",
        timeout=30.0,
    ) as client:
        response = await client.post(
            "/render",
            json={
                "files": bundle.get("files") or {},
                "values": values,
            },
        )

        if response.status_code != 200:
            try:
                detail = response.json().get("detail")
            except Exception:
                detail = response.text

            if isinstance(detail, dict):
                message = detail.get("message") or str(detail)
            else:
                message = str(detail)

            raise ValueError(f"TrueNAS renderer: {message}")

        return response.json()


async def _catalog_install_context(train: str, catalog_name: str, preferred_vmid=None):
    if not DOCKER_HOSTS:
        raise ValueError("No hi ha cap host Docker configurat")

    catalog = await load_catalog()
    entries = catalog_entries(catalog)

    app_entry = next(
        (
            entry
            for entry in entries
            if str(entry.get("train") or "") == train
            and str(entry.get("catalog_name") or "") == catalog_name
        ),
        None,
    )

    if app_entry is None:
        raise ValueError("Aplicació no trobada al catàleg")

    artifacts = await load_install_artifacts(app_entry)
    requirements = extract_requirements(artifacts)

    plan = build_install_plan(
        app_entry,
        DOCKER_HOSTS,
        requirements=requirements,
        preferred_vmid=preferred_vmid,
    )

    return app_entry, artifacts, requirements, plan


@app.post("/api/catalog/apps/{train}/{catalog_name}/install-prepare")
async def catalog_install_prepare(
    train: str,
    catalog_name: str,
    request: Request,
):
    try:
        body = await request.json()
        overrides = body.get("overrides") or {}
        secret_policy = str(
            body.get("secret_policy") or "reuse"
        ).strip().lower()

        if secret_policy not in ("reuse", "reset"):
            return {
                "ok": False,
                "error": "Política de secrets no vàlida",
            }

        if not isinstance(overrides, dict):
            return {
                "ok": False,
                "error": "overrides ha de ser un objecte",
            }

        target_vmid = body.get("target_vmid")
        app_entry, artifacts, requirements, plan = (
            await _catalog_install_context(train, catalog_name, preferred_vmid=target_vmid)
        )

        target = plan.get("recommended_target")
        if not target or target.get("protected"):
            return {
                "ok": False,
                "error": "No hi ha cap destí compatible disponible",
            }

        from app.app_config_store import load_app_config

        stored_config = {}
        if secret_policy == "reuse":
            stored_config = load_app_config(
                target.get("vmid"),
                catalog_name,
            )

        effective_overrides = dict(stored_config)
        effective_overrides.update(overrides)

        resolved = resolve_install_defaults(
            requirements,
            plan,
            overrides=effective_overrides,
        )

        validation = resolved.get("validation") or {}
        if not validation.get("valid"):
            return {
                "ok": False,
                "ready": False,
                "renderable": False,
                "mutating": False,
                "error": "La configuració no és completa",
                "validation": validation,
            }

        target = plan.get("recommended_target")
        if not target:
            return {
                "ok": False,
                "ready": False,
                "renderable": False,
                "mutating": False,
                "error": "No hi ha cap destí compatible resolt",
            }

        if target.get("protected"):
            return {
                "ok": False,
                "ready": False,
                "renderable": False,
                "mutating": False,
                "error": "El destí resolt està protegit",
            }

        automatic = resolved.get("automatic") or {}
        secrets = automatic.get("secrets") or []

        unresolved_secrets = [
            {
                "path": item.get("path"),
                "label": item.get("label"),
                "strategy": item.get("strategy"),
            }
            for item in secrets
            if not item.get("executable")
        ]

        bundle = await load_install_bundle(app_entry)
        render_values = _build_render_values(
            artifacts,
            resolved,
        )

        try:
            rendered = await _render_install_bundle(
                bundle,
                render_values,
            )
        except Exception as exc:
            return {
                "ok": False,
                "ready": False,
                "renderable": False,
                "mutating": False,
                "error": str(exc),
            }

        manifest = {
            "schema": 1,
            "app": {
                "train": train,
                "catalog_name": catalog_name,
                "title": (
                    app_entry.get("title")
                    or app_entry.get("name")
                    or catalog_name
                ),
                "version": artifacts.get("version"),
                "renderer_library": None,
            },
            "target": {
                "vmid": target.get("vmid"),
                "name": target.get("name"),
                "role": target.get("role"),
                "managed_storage_root": target.get("managed_storage_root"),
            },
            "storage": automatic.get("managed_storage") or [],
            "secrets": [
                {
                    "path": item.get("path"),
                    "label": item.get("label"),
                    "strategy": item.get("strategy"),
                    "executable": bool(item.get("executable")),
                    **(
                        {"length": item.get("length")}
                        if item.get("length") is not None
                        else {}
                    ),
                    **(
                        {"pair_id": item.get("pair_id")}
                        if item.get("pair_id") is not None
                        else {}
                    ),
                    **(
                        {"pair_role": item.get("pair_role")}
                        if item.get("pair_role") is not None
                        else {}
                    ),
                }
                for item in secrets
            ],
            "requirements": {
                "capabilities": requirements.get("capabilities") or [],
                "host_mounts": requirements.get("host_mounts") or [],
            },
            "render": {
                "validated": False,
                "services": [],
            },
            "review": resolved.get("review") or {},
        }

        ready = not unresolved_secrets

        return {
            "ok": True,
            "ready": ready,
            "renderable": True,
            "mutating": False,
            "unresolved_secrets": unresolved_secrets,
            "manifest": manifest,
        }

    except Exception as exc:
        return {
            "ok": False,
            "ready": False,
            "renderable": False,
            "mutating": False,
            "error": str(exc),
        }




install_sessions = {}
uninstall_sessions = {}


def _public_uninstall_session(session):
    return {
        "id": session.get("id"),
        "created_at": session.get("created_at"),
        "updated_at": session.get("updated_at"),
        "status": session.get("status"),
        "phase": session.get("phase"),
        "app": session.get("app"),
        "target": session.get("target"),
        "delete_storage": bool(session.get("delete_storage")),
        "progress": session.get("progress") or [],
        "console": session.get("console") or [],
        "cancel_requested": bool(session.get("cancel_requested")),
        "cancel_allowed": bool(session.get("cancel_allowed", True)),
        "cancelled_at": session.get("cancelled_at"),
        "error": session.get("error"),
        "completed_at": session.get("completed_at"),
    }


def _public_install_session(session):
    return {
        "id": session.get("id"),
        "created_at": session.get("created_at"),
        "updated_at": session.get("updated_at"),
        "status": session.get("status"),
        "phase": session.get("phase"),
        "app": session.get("app"),
        "target": session.get("target"),
        "progress": session.get("progress") or [],
        "console": session.get("console") or [],
        "cancel_requested": bool(session.get("cancel_requested")),
        "cancelled_at": session.get("cancelled_at"),
        "error": session.get("error"),
        "diagnostic": session.get("diagnostic"),
        "completed_at": session.get("completed_at"),
    }


@app.post("/api/catalog/apps/{train}/{catalog_name}/install-session")
async def create_install_session(
    train: str,
    catalog_name: str,
    request: Request,
):
    try:
        import asyncio
        from app.install_executor import new_progress, run_install

        body = await request.json()
        overrides = body.get("overrides") or {}
        secret_policy = str(
            body.get("secret_policy") or "reuse"
        ).strip().lower()

        if secret_policy not in ("reuse", "reset"):
            return {
                "ok": False,
                "error": "Política de reinstal·lació no vàlida",
            }

        if not isinstance(overrides, dict):
            return {
                "ok": False,
                "error": "overrides ha de ser un objecte",
            }

        target_vmid = body.get("target_vmid")
        app_entry, artifacts, requirements, plan = (
            await _catalog_install_context(train, catalog_name, preferred_vmid=target_vmid)
        )

        target = plan.get("recommended_target")
        if not target or target.get("protected"):
            return {
                "ok": False,
                "error": "No hi ha cap destí compatible disponible",
            }

        _assert_app_operation(target.get("vmid"), "install")

        from app.app_config_store import load_app_config

        stored_config = {}
        if secret_policy == "reuse":
            stored_config = load_app_config(
                target.get("vmid"),
                catalog_name,
            )

        effective_overrides = dict(stored_config)
        effective_overrides.update(overrides)

        resolved = resolve_install_defaults(
            requirements,
            plan,
            overrides=effective_overrides,
        )

        validation = resolved.get("validation") or {}
        if not validation.get("valid"):
            return {
                "ok": False,
                "error": "La configuració no és completa",
                "validation": validation,
            }

        automatic = resolved.get("automatic") or {}
        automatic_secrets = automatic.get("secrets") or []

        unresolved = [
            item
            for item in automatic_secrets
            if not item.get("executable")
        ]

        if unresolved:
            return {
                "ok": False,
                "error": "Hi ha secrets obligatoris sense resoldre",
                "unresolved_secrets": [
                    {
                        "path": item.get("path"),
                        "label": item.get("label"),
                    }
                    for item in unresolved
                ],
            }

        render_values = _build_render_values(
            artifacts,
            resolved,
        )

        private_values = {}
        persisted_config = {}

        for field in requirements.get("configuration") or []:
            path = str(field.get("path") or "").strip()
            if not path:
                continue

            current = resolved.get("values") or {}

            for part in path.split("."):
                if not isinstance(current, dict) or part not in current:
                    current = None
                    break
                current = current[part]

            if current in (None, "", [], {}):
                continue

            if field.get("private"):
                private_values[path] = current

            if path in effective_overrides:
                persisted_config[path] = current

        manifest = {
            "schema": 1,
            "app": {
                "train": train,
                "catalog_name": catalog_name,
                "title": (
                    app_entry.get("title")
                    or app_entry.get("name")
                    or catalog_name
                ),
                "version": artifacts.get("version"),
                "renderer_library": None,
            },
            "target": {
                "vmid": target.get("vmid"),
                "name": target.get("name"),
                "role": target.get("role"),
                "managed_storage_root": target.get(
                    "managed_storage_root"
                ),
            },
            "storage": automatic.get("managed_storage") or [],
            "secrets": [
                {
                    "path": item.get("path"),
                    "label": item.get("label"),
                    "strategy": item.get("strategy"),
                    "executable": bool(item.get("executable")),
                    **(
                        {"length": item.get("length")}
                        if item.get("length") is not None
                        else {}
                    ),
                    **(
                        {"pair_id": item.get("pair_id")}
                        if item.get("pair_id") is not None
                        else {}
                    ),
                    **(
                        {"pair_role": item.get("pair_role")}
                        if item.get("pair_role") is not None
                        else {}
                    ),
                }
                for item in automatic_secrets
            ],
            "requirements": {
                "capabilities": requirements.get("capabilities") or [],
                "host_mounts": requirements.get("host_mounts") or [],
            },
            "render": {
                "validated": False,
                "services": [],
            },
        }

        session_id = (
            "install-"
            + time.strftime("%Y%m%d-%H%M%S", time.localtime())
            + "-"
            + os.urandom(4).hex()
        )
        now = int(time.time())

        session = {
            "id": session_id,
            "created_at": now,
            "updated_at": now,
            "status": "created",
            "phase": "prepare",
            "app": manifest["app"],
            "target": manifest["target"],
            "progress": new_progress(),
            "console": [],
            "cancel_requested": False,
            "cancelled_at": None,
            "error": None,
            "completed_at": None,
        }

        install_sessions[session_id] = session

        from app.install_sessions import save_session
        save_session(_public_install_session(session))

        async def on_change(changed_session):
            from app.install_sessions import save_session

            install_sessions[session_id] = changed_session
            save_session(
                _public_install_session(changed_session)
            )

        context = {
            "manifest": manifest,
            "app_entry": app_entry,
            "render_values": render_values,
            "private_values": private_values,
            "persisted_config": persisted_config,
            "secret_policy": secret_policy,
            "bundle_loader": load_install_bundle,
            "render_function": _render_install_bundle,
            "hosts": DOCKER_HOSTS,
            "refresh_host": refresh_host,
        }

        asyncio.create_task(
            run_install(
                session,
                context,
                on_change,
            )
        )

        return {
            "ok": True,
            "session_id": session_id,
            "session": _public_install_session(session),
        }

    except HostOperationDeniedError as exc:
        return _policy_denied_response(exc)
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }


@app.get("/api/install/session/{session_id}")
async def get_install_session(session_id: str):
    session = install_sessions.get(session_id)

    if not session:
        from app.install_sessions import load_session
        session = load_session(session_id)

    if not session:
        return {
            "ok": False,
            "error": "Install session not found",
        }

    return {
        "ok": True,
        "session": _public_install_session(session),
    }


@app.post("/api/install/session/{session_id}/cancel")
async def cancel_install_session(session_id: str):
    session = install_sessions.get(session_id)

    if not session:
        return {
            "ok": False,
            "error": "La sessió no està activa o no existeix",
        }

    if session.get("status") not in ("running", "created"):
        return {
            "ok": False,
            "error": "La instal·lació ja no es pot cancel·lar",
            "session": _public_install_session(session),
        }

    session["cancel_requested"] = True
    session["status"] = "cancelling"
    session["updated_at"] = int(time.time())

    from app.install_sessions import save_session
    save_session(_public_install_session(session))

    return {
        "ok": True,
        "session": _public_install_session(session),
    }


@app.post("/api/apps/{ct}/{name}/uninstall-session")
async def create_uninstall_session(
    ct: int,
    name: str,
    request: Request,
):
    try:
        import uuid

        from app.install_sessions import save_session
        from app.uninstall_executor import (
            new_uninstall_progress,
            run_uninstall,
        )

        item=find_app(ct,name)

        if not item:
            return {
                "ok":False,
                "error":"Aplicació no trobada",
            }

        _assert_app_operation(ct, "uninstall")

        host=next(
            (
                h for h in DOCKER_HOSTS
                if int(h.get("ct",-1))==ct
            ),
            None,
        )

        if not host:
            return {
                "ok":False,
                "error":"Host Docker desconegut",
            }

        body=await request.json()
        delete_storage=bool(
            body.get("delete_storage",False)
        )

        # La comprovació autoritativa també existeix al wrapper.
        # Aquí la fem abans de crear una operació destructiva.
        from app.remote import run as remote_run

        await asyncio.to_thread(
            remote_run,
            host,
            "sudo -n /usr/local/sbin/controlcenter-install "
            f"is-managed {__import__('shlex').quote(name)}",
            30,
        )

        now=int(time.time())
        session_id="uninstall-"+uuid.uuid4().hex

        session={
            "id":session_id,
            "created_at":now,
            "updated_at":now,
            "status":"created",
            "phase":"verify",
            "app":{
                "name":name,
                "title":name,
            },
            "target":{
                "vmid":ct,
                "name":host.get("name"),
            },
            "delete_storage":delete_storage,
            "progress":new_uninstall_progress(),
            "console":[],
            "cancel_requested":False,
            "cancel_allowed":True,
            "cancelled_at":None,
            "error":None,
            "completed_at":None,
        }

        uninstall_sessions[session_id]=session
        save_session(
            _public_uninstall_session(session)
        )

        async def on_change(changed_session):
            uninstall_sessions[session_id]=changed_session
            save_session(
                _public_uninstall_session(
                    changed_session
                )
            )

        context={
            "app":name,
            "host":host,
            "delete_storage":delete_storage,
            "refresh_function":refresh_host,
        }

        asyncio.create_task(
            run_uninstall(
                session,
                context,
                on_change,
            )
        )

        return {
            "ok":True,
            "session_id":session_id,
            "session":_public_uninstall_session(
                session
            ),
        }

    except HostOperationDeniedError as exc:
        return _policy_denied_response(exc)
    except Exception as exc:
        return {
            "ok":False,
            "error":str(exc),
        }


@app.get("/api/uninstall/session/{session_id}")
async def get_uninstall_session(session_id: str):
    session=uninstall_sessions.get(session_id)

    if not session:
        from app.install_sessions import load_session
        session=load_session(session_id)

    if not session:
        return {
            "ok":False,
            "error":"Uninstall session not found",
        }

    return {
        "ok":True,
        "session":_public_uninstall_session(
            session
        ),
    }


@app.post("/api/uninstall/session/{session_id}/cancel")
async def cancel_uninstall_session(session_id: str):
    session=uninstall_sessions.get(session_id)

    if not session:
        return {
            "ok":False,
            "error":"La sessió no està activa o no existeix",
        }

    if (
        session.get("status") not in ("created","running")
        or not session.get("cancel_allowed",True)
    ):
        return {
            "ok":False,
            "error":"La desinstal·lació ja no es pot cancel·lar",
            "session":_public_uninstall_session(
                session
            ),
        }

    session["cancel_requested"]=True
    session["status"]="cancelling"
    session["updated_at"]=int(time.time())

    from app.install_sessions import save_session
    save_session(
        _public_uninstall_session(session)
    )

    return {
        "ok":True,
        "session":_public_uninstall_session(
            session
        ),
    }


@app.get("/api/catalog/apps/{train}/{catalog_name}/install-plan")
async def catalog_install_plan(train: str, catalog_name: str):
    try:
        catalog = await load_catalog()
        entries = catalog_entries(catalog)

        app_entry = next(
            (
                entry
                for entry in entries
                if str(entry.get("train") or "") == train
                and str(entry.get("catalog_name") or "") == catalog_name
            ),
            None,
        )

        if app_entry is None:
            return {
                "ok": False,
                "error": "Aplicació no trobada al catàleg",
            }

        artifacts = await load_install_artifacts(app_entry)
        requirements = extract_requirements(artifacts)

        default_host = next((
            host for host in site_config_store.SITE_CONFIG.hosts
            if host.id == site_config_store.SITE_CONFIG.default_install_host_id
        ), None)
        plan = build_install_plan(
            app_entry,
            DOCKER_HOSTS,
            requirements=requirements,
            preferred_vmid=default_host.vmid if default_host else None,
        )
        plan["feature_status"] = feature_statuses()["install_placement"]

        plan["resolved_defaults"] = resolve_install_defaults(
            requirements,
            plan,
        )

        target = plan.get("recommended_target") or {}
        saved_secrets = {}
        saved_config = {}

        if target.get("vmid"):
            from app.app_secret_store import load_app_secrets
            from app.app_config_store import load_app_config

            saved_secrets = load_app_secrets(
                target["vmid"],
                catalog_name,
            )
            saved_config = load_app_config(
                target["vmid"],
                catalog_name,
            )

        plan["saved_secrets"] = {
            "available": bool(saved_secrets),
            "count": len(saved_secrets),
        }

        plan["saved_config"] = {
            "available": bool(saved_config),
            "paths": sorted(saved_config.keys()),
        }

        return {
            "ok": True,
            "plan": plan,
        }

    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }


@app.post("/api/catalog/apps/{train}/{catalog_name}/install-resolve")
async def catalog_install_resolve(
    train: str,
    catalog_name: str,
    request: Request,
):
    try:
        body = await request.json()
        overrides = body.get("overrides") or {}
        secret_policy = str(
            body.get("secret_policy") or "reuse"
        ).strip().lower()

        if secret_policy not in ("reuse", "reset"):
            return {
                "ok": False,
                "error": "Política de reinstal·lació no vàlida",
            }

        if not isinstance(overrides, dict):
            return {
                "ok": False,
                "error": "overrides ha de ser un objecte",
            }

        catalog = await load_catalog()
        entries = catalog_entries(catalog)

        app_entry = next(
            (
                entry
                for entry in entries
                if str(entry.get("train") or "") == train
                and str(entry.get("catalog_name") or "") == catalog_name
            ),
            None,
        )

        if app_entry is None:
            return {
                "ok": False,
                "error": "Aplicació no trobada al catàleg",
            }

        artifacts = await load_install_artifacts(app_entry)
        requirements = extract_requirements(artifacts)

        target_vmid = body.get("target_vmid")
        default_host = next((
            host for host in site_config_store.SITE_CONFIG.hosts
            if host.id == site_config_store.SITE_CONFIG.default_install_host_id
        ), None)
        plan = build_install_plan(
            app_entry,
            DOCKER_HOSTS,
            requirements=requirements,
            preferred_vmid=target_vmid if target_vmid is not None else (default_host.vmid if default_host else None),
        )

        target = plan.get("recommended_target")
        if not target or target.get("protected"):
            return {
                "ok": False,
                "error": "No hi ha cap destí compatible disponible",
            }

        from app.app_config_store import load_app_config

        stored_config = {}
        if secret_policy == "reuse":
            stored_config = load_app_config(
                target.get("vmid"),
                catalog_name,
            )

        effective_overrides = dict(stored_config)
        effective_overrides.update(overrides)

        resolved = resolve_install_defaults(
            requirements,
            plan,
            overrides=effective_overrides,
        )

        return {
            "ok": True,
            "plan": plan,
            "resolved": resolved,
        }

    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }


@app.get("/api/catalog/apps")
async def catalog_apps():
    try:
        catalog=await load_catalog()
        entries=catalog_entries(catalog)

        installed=[]
        for item in state["apps"]:
            installed.append({
                "ct":item.get("ct"),
                "name":item.get("name"),
                "host":item.get("host"),
            })

        from app.app_lifecycle_store import load_app_lifecycle
        from app.app_secret_store import app_secrets_exist

        for entry in entries:
            names={
                str(entry.get("catalog_name") or "").strip().lower(),
                str(entry.get("name") or "").strip().lower(),
                str(entry.get("title") or "").strip().lower(),
            }

            matches=[
                item for item in installed
                if str(item.get("name") or "").strip().lower() in names
            ]

            entry["installed"]=bool(matches)
            entry["installations"]=matches

            preserved_targets=[]

            if not matches:
                app_name=str(
                    entry.get("catalog_name") or ""
                ).strip().lower()

                for host in DOCKER_HOSTS:
                    vmid=host.get("ct")
                    lifecycle=load_app_lifecycle(
                        vmid,
                        app_name,
                    )

                    preserved=(
                        lifecycle.get("state")=="preserved"
                        or app_secrets_exist(vmid,app_name)
                    )

                    if preserved:
                        preserved_targets.append({
                            "vmid":vmid,
                            "name":host.get("name"),
                        })

            entry["preserved"]=bool(preserved_targets)
            entry["preserved_targets"]=preserved_targets

            if matches:
                entry["lifecycle_state"]="installed"
            elif preserved_targets:
                entry["lifecycle_state"]="preserved"
            else:
                entry["lifecycle_state"]="clean"

        categories=sorted({
            category
            for entry in entries
            for category in entry.get("categories",[])
        },key=str.lower)

        return {
            "ok":True,
            "source":"truenas-catalog",
            "apps":entries,
            "categories":categories,
            "count":len(entries),
            "installed_count":sum(
                1 for entry in entries if entry.get("installed")
            ),
            "providers": provider_statuses(),
            "features": feature_statuses(),
        }

    except Exception as exc:
        return {
            "ok":False,
            "source":"truenas-catalog",
            "error":str(exc),
            "apps":[],
            "categories":[],
            "count":0,
            "installed_count":0,
            "providers": provider_statuses(),
            "features": feature_statuses(),
        }


@app.get("/api/apps/{ct}/{name}/update-assessment")
async def app_update_assessment(ct: int, name: str):
    item=find_app(ct,name)

    if not item:
        return {
            "ok":False,
            "error":"Application not found"
        }

    try:
        assessment=await catalog_assess(item)
        plan=build_plan(item,assessment)

        return {
            "ok":True,
            "supported":assessment.get("supported",False),
            "provider":"catalog",
            "assessment":assessment,
            "update_plan":plan
        }

    except Exception as exc:
        return {
            "ok":False,
            "supported":False,
            "provider":"catalog",
            "error":str(exc)
        }


@app.post("/api/apps/{ct}/{name}/update-preflight")
async def app_update_preflight(ct: int, name: str):
    item = find_app(ct, name)

    if not item:
        return {
            "ok": False,
            "error": "Application not found"
        }

    provider = get_provider(item)

    if not provider:
        return {
            "ok": True,
            "supported": False
        }

    try:
        assessment = await provider["assess"](item)
        host = next(
            (h for h in DOCKER_HOSTS if h["ct"] == ct),
            None
        )
        preflight = await provider["preflight"](
            assessment,
            host
        )

        return {
            "ok": True,
            "supported": True,
            "provider": provider["name"],
            "assessment": assessment,
            "preflight": preflight
        }

    except Exception as exc:
        return {
            "ok": False,
            "supported": True,
            "provider": provider["name"],
            "error": str(exc)
        }




@app.get("/api/update/immich/ready-session")
async def immich_ready_session():
    ready = [
        session
        for session in prepare_sessions.values()
        if session.get("provider") == "immich"
        and int(session.get("vmid", -1)) == 113
        and session.get("status") == "ready"
        and session.get(
            "provider_protection", {}
        ).get("verified")
        and session.get(
            "protection", {}
        ).get("verified")
    ]

    if not ready:
        return {
            "ok": True,
            "ready": False
        }

    session = max(
        ready,
        key=lambda x: int(
            x.get("created_at", 0)
        )
    )

    return {
        "ok": True,
        "ready": True,
        "session": session
    }


@app.post("/api/update/immich/recover-ready")
async def immich_recover_ready():
    try:
        _assert_app_operation(113, "update")
    except HostOperationDeniedError as exc:
        return _policy_denied_response(exc)

    host = next(
        (
            h for h in DOCKER_HOSTS
            if int(h.get("ct", -1)) == 113
        ),
        None
    )

    if not host:
        return {
            "ok": False,
            "error": "Immich host not found"
        }

    dump_file = (
        "immich-pre-update-20260920-182105.dump"
    )
    dump_size = 810357139

    try:
        out = await asyncio.to_thread(
            _run_remote,
            host,
            (
                "test -s "
                "/home/controlcenter/update-backups/"
                + dump_file
                + " && stat -c '%s' "
                "/home/controlcenter/update-backups/"
                + dump_file
            )
        )

        if int(out.strip()) != dump_size:
            raise RuntimeError(
                "Prepared PostgreSQL dump size mismatch"
            )

        resources = await pve_get("/cluster/resources?type=vm")
        matches = [row for row in resources if row.get("type") == "lxc"
                   and int(row.get("vmid", -1)) == 113 and row.get("node")]
        if len(matches) != 1:
            raise RuntimeError("Immich resource node unavailable")
        node = matches[0]["node"]
        items = await pve_get(f"/nodes/{node}/storage/local/content")

        volume = (
            "local:backup/"
            "vzdump-lxc-113-2026_09_20-20_22_17.tar.zst"
        )

        backup = next(
            (
                x for x in items
                if x.get("volid") == volume
                and x.get("content") == "backup"
                and int(x.get("vmid", -1)) == 113
            ),
            None
        )

        if not backup:
            raise RuntimeError(
                "Prepared PVE backup no longer exists"
            )

        session_id = (
            "recovered-immich-"
            + time.strftime(
                "%Y%m%d-%H%M%S",
                time.localtime()
            )
        )

        prepare_sessions[session_id] = {
            "id": session_id,
            "created_at": int(time.time()),
            "provider": "immich",
            "vmid": 113,
            "provider_completed_at": 1789928537,
            "provider_protection": {
                "type": "postgresql",
                "file": dump_file,
                "size": dump_size,
                "verified": True
            },
            "protection": {
                "ok": True,
                "vmid": 113,
                "node": node,
                "method": "vzdump",
                "storage": "local",
                "volume": volume,
                "size": int(backup.get("size") or 0),
                "ctime": int(backup.get("ctime") or 0),
                "verified": True
            },
            "status": "ready",
            "recovered": True
        }

        return {
            "ok": True,
            "session_id": session_id,
            "status": "ready"
        }

    except Exception as e:
        return {
            "ok": False,
            "error": str(e)
        }


@app.post("/api/update/immich/execute")
async def immich_execute_update(
    session_id: str,
    target_version: str
):
    session = prepare_sessions.get(session_id)

    if not session:
        return {
            "ok": False,
            "error": "Prepare session not found"
        }

    try:
        _assert_app_operation(session.get("vmid"), "update")
    except HostOperationDeniedError as exc:
        return _policy_denied_response(exc)

    if session.get("status") != "ready":
        return {
            "ok": False,
            "error": "Prepare session is not READY"
        }

    if session.get("provider") != "immich":
        return {
            "ok": False,
            "error": "Prepare session is not for Immich"
        }

    if int(session.get("vmid", -1)) != 113:
        return {
            "ok": False,
            "error": "Prepare session is not for CT113"
        }

    if not (
        session.get("provider_protection", {}).get("verified")
        and session.get("protection", {}).get("verified")
    ):
        return {
            "ok": False,
            "error": "Prepare protection is not verified"
        }

    if target_version != "v3.2.2":
        return {
            "ok": False,
            "error": "Unsupported target version"
        }

    host = next(
        (
            h for h in DOCKER_HOSTS
            if int(h.get("ct", -1)) == 113
        ),
        None
    )

    if not host:
        return {
            "ok": False,
            "error": "Immich host not found"
        }

    session["status"] = "updating"
    session["update_started_at"] = int(time.time())

    try:
        result = await asyncio.to_thread(
            execute_immich_update,
            host,
            target_version
        )

        session["status"] = "updated"
        session["update_completed_at"] = int(time.time())
        session["update_result"] = result

        return {
            "ok": True,
            "session_id": session_id,
            "result": result
        }

    except Exception as e:
        session["status"] = "update_failed"
        session["update_error"] = str(e)

        return {
            "ok": False,
            "session_id": session_id,
            "error": str(e),
            "rollback_available": True
        }


@app.post("/api/apps/{ct}/{name}/restart")
async def restart_app(ct: int, name: str):
    item = find_app(ct, name)

    if not item:
        return {
            "ok": False,
            "error": "Application not found"
        }

    try:
        _assert_app_operation(ct, "restart")
    except HostOperationDeniedError as exc:
        return _policy_denied_response(exc)

    try:
        await asyncio.to_thread(
            restart_compose_app,
            item
        )

        return {
            "ok": True,
            "ct": ct,
            "app": name
        }

    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc)
        }


def docker_project_action(item, action):
    if action not in ("start", "stop"):
        raise RuntimeError("Invalid action")

    if item.get("deployment_type") == "standalone":
        return standalone_container_action(item, action)

    ct = item["ct"]
    project = item.get("deployment_name") or item["name"]

    host = next((h for h in DOCKER_HOSTS if h["ct"] == ct), None)
    if not host:
        raise RuntimeError("Unknown host")

    import shlex
    if host.get("managed_app_host"):
        from app.remote import run as remote_run
        return remote_run(
            host,
            "sudo -n /usr/local/sbin/controlcenter-install "
            f"project-action {shlex.quote(project)} {shlex.quote(action)}",
            90,
        )
    return _legacy_docker_remote(
        host,
        "ids=$(docker ps -aq --filter "
        f"{shlex.quote('label=com.docker.compose.project=' + project)}); "
        '[ -n "$ids" ] || exit 1; '
        f"docker {shlex.quote(action)} $ids",
        90,
    )


@app.post("/api/apps/{ct}/{name}/stop")
async def stop_app(ct: int, name: str):
    item = find_app(ct, name)
    if not item:
        return {"ok": False, "error": "Application not found"}

    try:
        _assert_app_operation(ct, "stop")
    except HostOperationDeniedError as exc:
        return _policy_denied_response(exc)

    try:
        await asyncio.to_thread(docker_project_action, item, "stop")
        return {"ok": True, "ct": ct, "app": name, "action": "stop"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@app.post("/api/apps/{ct}/{name}/start")
async def start_app(ct: int, name: str):
    item = find_app(ct, name)
    if not item:
        return {"ok": False, "error": "Application not found"}

    try:
        _assert_app_operation(ct, "start")
    except HostOperationDeniedError as exc:
        return _policy_denied_response(exc)

    try:
        await asyncio.to_thread(docker_project_action, item, "start")
        return {"ok": True, "ct": ct, "app": name, "action": "start"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}



def docker_component_logs(item, component, tail=200):
    ct = item["ct"]

    valid = [
        c.get("name")
        for c in item.get("components", [])
        if c.get("name")
    ]

    if component not in valid:
        raise RuntimeError("Component not found in application")

    host = next((h for h in DOCKER_HOSTS if h["ct"] == ct), None)
    if not host:
        raise RuntimeError("Unknown host")

    tail = max(20, min(int(tail), 1000))

    import shlex
    if host.get("managed_app_host"):
        from app.remote import run as remote_run
        return remote_run(
            host,
            "sudo -n /usr/local/sbin/controlcenter-install "
            f"logs app {shlex.quote(component)} {tail} 2>&1",
            30,
        )
    return _legacy_docker_remote(
        host,
        f"docker logs --tail {tail} --timestamps {shlex.quote(component)} 2>&1",
        20,
    )


@app.get("/api/apps/{ct}/{name}/logs/{component}")
async def app_logs(ct: int, name: str, component: str, tail: int = 200):
    item = find_app(ct, name)
    if not item:
        return {"ok": False, "error": "Application not found"}

    try:
        _assert_app_operation(ct, "logs")
    except HostOperationDeniedError as exc:
        return _policy_denied_response(exc)

    try:
        output = await asyncio.to_thread(
            docker_component_logs,
            item,
            component,
            tail
        )
        return {
            "ok": True,
            "ct": ct,
            "app": name,
            "component": component,
            "logs": output
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}




_proxy_health_lock = asyncio.Lock()
_proxy_health_cache = {
    "time": 0,
    "data": {}
}

async def check_http_endpoint(domain):
    import time

    started=time.monotonic()
    npm_config = site_config_store.SITE_CONFIG.provider_config("npm")
    resolve_ip = npm_config.get("proxy_resolve_ip")

    cmd=[
        "curl",
        "-sk",
        "--connect-timeout","3",
        "--max-time","5",
        "-o","/dev/null",
        "-w","%{http_code}",
    ]
    if resolve_ip:
        cmd += ["--resolve", f"{domain}:443:{resolve_ip}"]

    cmd.append(f"https://{domain}/")

    try:
        proc=await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout,stderr=await proc.communicate()

        status_text=stdout.decode().strip()
        status=int(status_text) if status_text.isdigit() else None
        ms=round((time.monotonic()-started)*1000)

        if proc.returncode==0 and status is not None and status >= 100:
            return {
                "ok": status < 400,
                "reachable": True,
                "scheme": "https",
                "status": status,
                "ms": ms
            }

        return {
            "ok": False,
            "reachable": False,
            "scheme": "https",
            "status": status if status and status >= 100 else None,
            "ms": ms,
            "error": stderr.decode().strip()[:160]
        }

    except Exception as exc:
        return {
            "ok": False,
            "reachable": False,
            "scheme": None,
            "status": None,
            "ms": round((time.monotonic()-started)*1000),
            "error": f"{type(exc).__name__}: {str(exc)}".rstrip()
        }

async def check_tcp_endpoint(host,port):
    import time
    started=time.monotonic()

    try:
        reader,writer=await asyncio.wait_for(
            asyncio.open_connection(host,int(port)),
            timeout=2.0
        )

        writer.close()
        await writer.wait_closed()

        return {
            "ok": True,
            "ms": round((time.monotonic()-started)*1000)
        }

    except Exception as exc:
        return {
            "ok": False,
            "ms": round((time.monotonic()-started)*1000),
            "error": str(exc)[:160]
        }

@app.get("/api/proxy-health")
async def proxy_health():
    async with _proxy_health_lock:
        return await _proxy_health_read()

async def _proxy_health_read():
    import sqlite3
    import json
    import time

    npm = await asyncio.to_thread(npm_status)
    if not npm.get("available"):
        return unavailable_response(
            "proxy",
            npm,
            "Nginx Proxy Manager no està configurat.",
            cached=False,
            checks={"domains": {}, "targets": {}},
        )

    now=time.monotonic()

    from app.npm_discovery import snapshot
    rows = (await asyncio.to_thread(snapshot, site_config_store.SITE_CONFIG))["rows"]
    inventory_key = repr(rows)
    if (
        _proxy_health_cache["data"]
        and _proxy_health_cache.get("inventory_key") == inventory_key
        and now-_proxy_health_cache["time"] < 60
    ):
        return {
            "ok": True,
            "cached": True,
            "checks": _proxy_health_cache["data"]
        }



    domains={}
    targets={}

    for row in rows:
        try:
            names=json.loads(row["domain_names"] or "[]")
        except Exception:
            names=[]

        for domain in names:
            if domain and not domain.startswith("192.168."):
                domains[domain]=domain

        key=f'{row["forward_host"]}:{row["forward_port"]}'
        targets[key]=(row["forward_host"],row["forward_port"])

    domain_keys=list(domains)
    target_keys=list(targets)

    semaphore = asyncio.Semaphore(5)
    async def probe(domain):
        async with semaphore:
            result = await check_http_endpoint(domain)
            if not result.get("reachable"):
                result = await check_http_endpoint(domain)
            status = result.get("status")
            result["health"] = ("OK" if status and status < 400 else
                                "Crític" if not status or status >= 500 or status == 404 else "Avís")
            return result
    domain_results=await asyncio.gather(*[probe(domains[k]) for k in domain_keys])

    target_results=await asyncio.gather(*[
        check_tcp_endpoint(*targets[k])
        for k in target_keys
    ])

    checks={
        "domains":dict(zip(domain_keys,domain_results)),
        "targets":dict(zip(target_keys,target_results))
    }

    _proxy_health_cache["inventory_key"]=inventory_key
    _proxy_health_cache["time"]=now
    _proxy_health_cache["data"]=checks

    return {
        "ok": True,
        "cached": False,
        "checks": checks
    }

@app.get("/api/proxy-hosts")
async def proxy_hosts():
    import sqlite3
    import json

    npm = await asyncio.to_thread(npm_status)
    if not npm.get("available"):
        return unavailable_response(
            "proxy",
            npm,
            "Nginx Proxy Manager no està configurat.",
            count=0,
            active=0,
            hosts=[],
        )

    try:
        from app.npm_discovery import snapshot
        rows = (await asyncio.to_thread(snapshot, site_config_store.SITE_CONFIG))["rows"]

        result = []

        for row in rows:
            try:
                domains = json.loads(row["domain_names"] or "[]")
            except Exception:
                domains = [row["domain_names"]] if row["domain_names"] else []

            result.append({
                "id": row["id"],
                "domains": domains,
                "scheme": row["forward_scheme"],
                "host": row["forward_host"],
                "port": row["forward_port"],
                "enabled": bool(row["enabled"]),
                "certificate_id": row["certificate_id"],
                "certificate_expires_on": row.get("certificate_expires_on")
            })

        return {
            "ok": True,
            "count": len(result),
            "active": sum(1 for x in result if x["enabled"]),
            "hosts": result
        }

    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
            "hosts": []
        }

app.mount(
    "/static",
    StaticFiles(directory=STATIC_ROOT),
    name="static"
)


async def _storage_for_node(node, proxmox, ssh_node):
    result = {"node": node, "storages": [], "pools": [], "disks": [], "disk_error": None}
    storages = []
    if proxmox.get("available"):
        try:
            storages = await pve_get(f"/nodes/{node}/storage")
        except Exception as e:
            result["storage_error"] = str(e)
    else:
        result["storage_error"] = (
            "Proxmox no està configurat."
            if not proxmox.get("configured")
            else "Proxmox no està disponible."
        )

    try:
        pools = (
            await pve_get(f"/nodes/{node}/disks/zfs")
            if proxmox.get("available")
            else []
        )
        for pool in pools:
            size = int(pool.get("size") or 0)
            alloc = int(pool.get("alloc") or 0)
            free = int(pool.get("free") or 0)
            result["pools"].append({
                "name": pool.get("name"),
                "type": "ZFS",
                "health": pool.get("health"),
                "size": size,
                "alloc": alloc,
                "free": free,
                "frag": pool.get("frag"),
                "dedup": pool.get("dedup"),
                "usage": round((alloc / size) * 100, 1) if size else 0
            })
    except Exception as e:
        result["pool_error"] = str(e)

    for item in storages:
        total = int(item.get("total") or 0)
        used = int(item.get("used") or 0)
        avail = int(item.get("avail") or 0)

        result["storages"].append({
            "name": item.get("storage"),
            "type": item.get("type"),
            "content": item.get("content"),
            "active": bool(item.get("active")),
            "enabled": bool(item.get("enabled", 1)),
            "shared": bool(item.get("shared")),
            "total": total,
            "used": used,
            "avail": avail,
            "usage": round((used / total) * 100, 1) if total else 0
        })

    try:
        disks = (
            await pve_get(f"/nodes/{node}/disks/list")
            if proxmox.get("available")
            else []
        )

        for disk in disks:
            devpath = disk.get("devpath")
            temperature = disk.get("temperature")
            health = disk.get("health")
            wearout = disk.get("wearout")

            if devpath:
                try:
                    import re
                    import urllib.parse

                    smart = await pve_get(
                        f"/nodes/{node}/disks/smart?disk=" +
                        urllib.parse.quote(devpath, safe="")
                    )

                    health = smart.get("health") or health
                    wearout = smart.get("wearout", wearout)

                    match = re.search(
                        r"^Temperature:\s+(\d+)\s+Celsius",
                        smart.get("text") or "",
                        re.MULTILINE
                    )
                    if match:
                        temperature = int(match.group(1))
                    for attribute in smart.get("attributes") or []:
                        if str(attribute.get("id")) in ("190", "194") and temperature is None:
                            raw = str(attribute.get("raw") or "").split()
                            if raw and raw[0].isdigit():
                                temperature = int(raw[0])
                except Exception:
                    pass

            result["disks"].append({
                "devpath": devpath,
                "model": disk.get("model"),
                "serial": disk.get("serial"),
                "size": int(disk.get("size") or 0),
                "type": disk.get("type"),
                "health": health,
                "wearout": wearout,
                "temperature": temperature,
                "used": disk.get("used"),
                "source": "Proxmox"
            })
    except Exception as e:
        result["disk_error"] = str(e)

    # SSH topology is only valid for the node identified by the SSH endpoint.
    try:
        if node != ssh_node:
            raise RuntimeError("Node-specific SSH topology unavailable")
        from app.disk_topology import enrich
        block = json.loads(await asyncio.to_thread(_pve_network_command, "lsblk -J -b -o NAME,PATH,TYPE,FSTYPE,MOUNTPOINTS,SIZE,FSUSED,PKNAME", 10))
        enrich(result, block)
        try:
            from app.disk_topology import associate_unimported
            inactive = await asyncio.to_thread(_pve_network_command, "LC_ALL=C zpool import", 20)
            associate_unimported(result, block, inactive)
        except Exception:
            pass
        try:
            zfs = await asyncio.to_thread(_pve_network_command, "zpool status -P -L", 10)
            from app.disk_topology import associate_zfs
            associate_zfs(result, block, zfs)
        except Exception:
            pass
        try:
            lvm = json.loads(await asyncio.to_thread(_pve_network_command, "pvs --reportformat json --units b --nosuffix -o pv_name,vg_name,pv_size,pv_free", 10))
            from app.disk_topology import associate_lvm
            associate_lvm(result, block, lvm)
            configs = await pve_get("/storage")
            from app.disk_topology import associate_logical
            associate_logical(result, block, configs)

        except Exception:
            pass
    except Exception as exc:
        result["topology_unavailable"] = True
        result["topology_error"] = str(exc)
    try:
        from app.disk_topology import associate_guest_config
        pci_paths = ""
        try:
            if node != ssh_node:
                raise RuntimeError("Node-specific SSH topology unavailable")
            pci_paths = await asyncio.to_thread(_pve_network_command, "for d in /sys/class/block/*; do printf '%s %s\\n' \"${d##*/}\" \"$(readlink -f \"$d\")\"; done", 10)
        except Exception:
            pass
        guests = await pve_get(f"/nodes/{node}/qemu")
        for guest in guests:
            try:
                config = await pve_get(f"/nodes/{node}/qemu/{int(guest['vmid'])}/config")
                associate_guest_config(result, guest, config)
                # PCI passthrough exposes the controller rather than a raw disk path.
                import re
                for key, value in config.items():
                    if not re.fullmatch(r"hostpci\d+", key) or not isinstance(value, str):
                        continue
                    for address in re.findall(r"(?:[0-9a-fA-F]{4}:)?[0-9a-fA-F]{2}:[0-9a-fA-F]{2}(?:\.[0-7])?", value.split(",")[0]):
                        if not address.startswith("0000:") and address.count(":")==1:
                            address = "0000:"+address
                        from app.disk_topology import associate_pci_guest
                        associate_pci_guest(result, guest, address, pci_paths)
            except Exception:
                continue
    except Exception:
        pass
    # Native API fallback also works without host SSH.
    from app.disk_topology import associate_zfs
    for pool in result["pools"]:
        try:
            import urllib.parse
            detail = await pve_get(f"/nodes/{node}/disks/zfs/{urllib.parse.quote(pool['name'], safe='')}")
            from app.disk_topology import associate_api_pool
            associate_api_pool(result, pool, detail)
        except Exception:
            pass


    for field in ("storages", "pools", "disks"):
        for item in result[field]:
            item["node"] = node
    return result


async def _storage_nodes(proxmox):
    result = {"node": None, "nodes": [], "storages": [], "pools": [], "disks": [],
              "disk_error": None, "node_errors": {}}
    if not proxmox.get("available"):
        result["disk_error"] = "Proxmox no està disponible."
        return result
    try:
        nodes = sorted({str(row["node"]) for row in await pve_get("/nodes") if row.get("node")})
        if not nodes:
            raise RuntimeError("No Proxmox nodes discovered")
    except Exception as exc:
        result["disk_error"] = str(exc)
        return result
    result["nodes"] = nodes
    result["node"] = nodes[0] if len(nodes) == 1 else None
    ssh_node = None
    try:
        # PVE node name is authoritative; never infer it from a configured IP.
        candidate = (await asyncio.to_thread(_pve_network_command, "hostname -s", 10)).strip()
        if candidate in nodes:
            ssh_node = candidate
    except Exception:
        pass
    for node in nodes:
        try:
            local = await _storage_for_node(node, proxmox, ssh_node)
            for field in ("storages", "pools", "disks"):
                result[field].extend(local[field])
            errors = {key: value for key, value in local.items()
                      if key.endswith("_error") and value}
            if errors:
                result["node_errors"][node] = errors
        except Exception as exc:
            result["node_errors"][node] = {"disk_error": str(exc)}
    for field in ("disk_error", "pool_error", "storage_error", "topology_error"):
        errors = [f"{node}: {values[field]}" for node, values in result["node_errors"].items() if values.get(field)]
        if errors:
            result[field] = "; ".join(errors)
    result["topology_unavailable"] = any("topology_error" in errors for errors in result["node_errors"].values())
    return result


@app.get("/api/storage")
async def get_storage():
    proxmox = proxmox_status()
    truenas = truenas_status()
    result = await _storage_nodes(proxmox)
    result.update(ok=True, status=feature_statuses()["storage"]["status"],
                  providers={"proxmox": proxmox, "truenas": truenas})

    # TrueNAS pools and physical RAID members
    result["truenas_pools"] = []
    result["truenas_error"] = None

    truenas_config = site_config_store.SITE_CONFIG.provider_config("truenas")

    if not truenas_config:
        result["truenas_configured"] = False
        return result

    try:

        remote_cmd = (
            "python3 -c '"
            "import json,subprocess;"
            "call=lambda *a: json.loads(subprocess.check_output("
            "[chr(109)+chr(105)+chr(100)+chr(99)+chr(108)+chr(116),"
            "chr(99)+chr(97)+chr(108)+chr(108),*a],text=True));"
            "print(json.dumps({"
            "chr(100)+chr(105)+chr(115)+chr(107)+chr(115):call(chr(100)+chr(105)+chr(115)+chr(107)+chr(46)+chr(113)+chr(117)+chr(101)+chr(114)+chr(121)),"
            "chr(116)+chr(101)+chr(109)+chr(112)+chr(101)+chr(114)+chr(97)+chr(116)+chr(117)+chr(114)+chr(101)+chr(115):call(chr(100)+chr(105)+chr(115)+chr(107)+chr(46)+chr(116)+chr(101)+chr(109)+chr(112)+chr(101)+chr(114)+chr(97)+chr(116)+chr(117)+chr(114)+chr(101)+chr(115)),"
            "chr(112)+chr(111)+chr(111)+chr(108)+chr(115):call(chr(112)+chr(111)+chr(111)+chr(108)+chr(46)+chr(113)+chr(117)+chr(101)+chr(114)+chr(121))"
            "}))'"
        )

        if truenas_config.get("credential_ref") and truenas_config.get("host_key_records"):
            tn = json.loads(await asyncio.to_thread(ssh_run, ssh_settings.network_host(truenas_config), remote_cmd, timeout=20))
        else:
            proc = await asyncio.to_thread(
                subprocess.run,
                [
                "ssh",
                "-i", truenas_config.get("ssh_key_path", SSH_KEY),
                "-o", "BatchMode=yes",
                "-o", "ConnectTimeout=5",
                f"{truenas_config.get('ssh_user','truenas_admin')}@{truenas_config.get('host')}",
                remote_cmd
            ],
            capture_output=True,
            text=True,
            timeout=15
        )

            if proc.returncode != 0:
                raise RuntimeError(proc.stderr.strip() or "TrueNAS SSH failed")

            tn = json.loads(proc.stdout)
        disk_by_name = {
            d.get("name"): d
            for d in tn.get("disks", [])
            if d.get("name")
        }
        temperatures = tn.get("temperatures") or {}

        for pool in tn.get("pools", []):
            topology = pool.get("topology") or {}
            members = []
            raid_types = []

            def leaves(vdev):
                if vdev.get("children"):
                    for child in vdev["children"]:
                        yield from leaves(child)
                else:
                    yield vdev

            for vdev in topology.get("data") or []:
                if vdev.get("type"):
                    raid_types.append(vdev.get("type"))

                for child in leaves(vdev):
                    disk_name = child.get("disk")
                    if not disk_name:
                        continue

                    disk = disk_by_name.get(disk_name, {})
                    stats = child.get("stats") or {}

                    members.append({
                        "name": disk_name,
                        "device": child.get("device"),
                        "path": child.get("path"),
                        "model": disk.get("model"),
                        "serial": disk.get("serial"),
                        "size": int(disk.get("size") or 0),
                        "type": disk.get("type"),
                        "rotationrate": disk.get("rotationrate"),
                        "temperature": temperatures.get(disk_name),
                        "health": child.get("status"),
                        "read_errors": int(stats.get("read_errors") or 0),
                        "write_errors": int(stats.get("write_errors") or 0),
                        "checksum_errors": int(stats.get("checksum_errors") or 0)
                    })

            if pool.get("name"):
                result["truenas_pools"].append({
                    "name": pool.get("name"),
                    "health": pool.get("status"),
                    "raid": " + ".join(dict.fromkeys(raid_types)),
                    "size": int(pool.get("size") or 0),
                    "alloc": int(pool.get("allocated") or 0),
                    "free": int(pool.get("free") or 0),
                    "usage": round(
                        (float(pool.get("allocated") or 0) /
                         float(pool.get("size") or 1)) * 100, 1
                    ),
                    "frag": next((
                        int((v.get("stats") or {}).get("fragmentation") or 0)
                        for v in (topology.get("data") or [])
                        if (v.get("stats") or {}).get("fragmentation") is not None
                    ), None),
                    "members": members
                })

    except Exception as e:
        result["truenas_error"] = str(e)

    return result


@app.get("/")
async def index():
    return FileResponse(
        os.path.join(STATIC_ROOT, "index.html")
    )



prepare_sessions = {}


@app.post("/api/update/prepare-session")
async def create_prepare_session(
    ct: int = None,
    name: str = None
):
    session_id = (
        time.strftime("%Y%m%d-%H%M%S", time.localtime())
        + "-"
        + os.urandom(4).hex()
    )

    now = int(time.time())

    session = {
        "id": session_id,
        "created_at": now,
        "provider_completed_at": None,
        "provider": None,
        "vmid": ct,
        "app": name,
        "installed": None,
        "target": None,
        "plan": None,
        "protection": None,
        "protection_actions": [],
        "status": "created"
    }

    if ct is not None or name is not None:
        if ct is None or not name:
            return {
                "ok": False,
                "error": "Both ct and name are required"
            }

        item = find_app(ct, name)

        if not item:
            return {
                "ok": False,
                "error": "Application not found"
            }

        try:
            _assert_app_operation(ct, "update")
        except HostOperationDeniedError as exc:
            return _policy_denied_response(exc)

        try:
            assessment = await catalog_assess(item)
            plan = build_plan(item, assessment)

            if plan.get("status") != "READY_FOR_PREFLIGHT":
                return {
                    "ok": False,
                    "error": "Application is not ready for update preparation"
                }

            session["installed"] = plan.get("installed")
            session["target"] = plan.get("target")
            session["plan"] = plan

        except Exception as exc:
            return {
                "ok": False,
                "error": str(exc)
            }

    from app.update_sessions import save_session

    save_session(session)
    prepare_sessions[session_id] = session

    return {
        "ok": True,
        "session_id": session_id,
        "created_at": now,
        "session": session
    }



@app.get("/api/update/prepare-session/{session_id}")
async def get_prepare_session(session_id: str):
    from app.update_sessions import load_session

    session = prepare_sessions.get(session_id)

    if not session:
        session = load_session(session_id)

        if session:
            prepare_sessions[session_id] = session

    if not session:
        return {
            "ok": False,
            "error": "Prepare session not found"
        }

    return {
        "ok": True,
        "session": session
    }


@app.post("/api/update/docker-compose/prepare")
async def docker_compose_prepare(
    session_id: str,
    app_key: str
):
    session = prepare_sessions.get(session_id)

    if not session:
        return {
            "ok": False,
            "error": "Invalid or expired prepare session"
        }

    try:
        _assert_app_operation(112, "update")
    except HostOperationDeniedError as exc:
        return _policy_denied_response(exc)

    if session.get("provider_completed_at"):
        return {
            "ok": False,
            "error": "Provider protection already completed"
        }

    if app_key not in ("112:radarr", "ct112:radarr"):
        return {
            "ok": False,
            "error": "Unsupported Docker Compose application"
        }

    host = next(
        (
            h for h in DOCKER_HOSTS
            if int(h.get("ct", -1)) == 112
        ),
        None
    )

    if not host:
        return {
            "ok": False,
            "error": "Radarr host not found"
        }

    compose_file = "/opt/media/radarr/docker-compose.yml"

    try:
        result = await asyncio.to_thread(
            prepare_radarr_backup,
            host,
            compose_file
        )

        if not result.get("verified"):
            return {
                "ok": False,
                "error": "Radarr protection verification failed"
            }

        completed_at = int(time.time())

        session["provider"] = "docker-compose"
        session["vmid"] = 112
        session["provider_completed_at"] = completed_at
        session["provider_protection"] = {
            "type": result.get("type"),
            "app": "radarr",
            "file": result.get("file"),
            "size": result.get("size"),
            "compose_backup": result.get("compose_backup"),
            "verified": True
        }
        session["protection_policy"] = "provider-only"
        session["status"] = "ready"

        result["session_id"] = session_id
        result["completed_at"] = completed_at

        return result

    except Exception as e:
        return {
            "ok": False,
            "error": str(e)
        }


@app.post("/api/update/docker-compose/execute")
async def docker_compose_execute(
    session_id: str,
    app_key: str
):
    session = prepare_sessions.get(session_id)

    if not session:
        return {
            "ok": False,
            "error": "Invalid or expired prepare session"
        }

    try:
        _assert_app_operation(112, "update")
    except HostOperationDeniedError as exc:
        return _policy_denied_response(exc)

    protection = session.get("provider_protection") or {}

    if (
        session.get("status") != "ready"
        or session.get("provider") != "docker-compose"
        or session.get("protection_policy") != "provider-only"
        or int(session.get("vmid") or -1) != 112
        or protection.get("verified") is not True
        or protection.get("app") != "radarr"
    ):
        return {
            "ok": False,
            "error": "Prepare session is not ready for Radarr update"
        }

    if app_key not in ("112:radarr", "ct112:radarr"):
        return {
            "ok": False,
            "error": "Unsupported Docker Compose application"
        }

    compose_backup = protection.get("compose_backup")

    if not compose_backup:
        return {
            "ok": False,
            "error": "Verified Compose backup not found in session"
        }

    host = next(
        (
            h for h in DOCKER_HOSTS
            if int(h.get("ct", -1)) == 112
        ),
        None
    )

    if not host:
        return {
            "ok": False,
            "error": "Radarr host not found"
        }

    session["status"] = "updating"

    try:
        result = await asyncio.to_thread(
            execute_radarr_update,
            host,
            compose_backup
        )

        if not result.get("verified"):
            raise RuntimeError(
                "Post-update verification failed"
            )

        session["status"] = "completed"
        session["completed_at"] = int(time.time())
        session["update_result"] = result

        result["session_id"] = session_id
        result["completed_at"] = session["completed_at"]

        return result

    except Exception as e:
        session["status"] = "update_failed"
        session["update_error"] = str(e)

        return {
            "ok": False,
            "error": str(e),
            "session_id": session_id
        }


@app.post("/api/update/immich/prepare-database")
async def immich_prepare_database(session_id: str):
    session = prepare_sessions.get(session_id)

    if not session:
        return {
            "ok": False,
            "error": "Invalid or expired prepare session"
        }

    try:
        _assert_app_operation(113, "update")
    except HostOperationDeniedError as exc:
        return _policy_denied_response(exc)

    if session.get("provider_completed_at"):
        return {
            "ok": False,
            "error": "Provider protection already completed"
        }

    host = next(
        (
            h for h in DOCKER_HOSTS
            if int(h.get("ct", -1)) == 113
        ),
        None
    )

    if not host:
        return {
            "ok": False,
            "error": "Immich host not found"
        }

    try:
        result = await asyncio.to_thread(
            prepare_immich_database_backup,
            host
        )

        if not result.get("verified"):
            return {
                "ok": False,
                "error": "Database backup verification failed"
            }

        completed_at = int(time.time())

        session["provider"] = "immich"
        session["vmid"] = 113
        session["provider_completed_at"] = completed_at
        session["provider_protection"] = {
            "type": result.get("type"),
            "file": result.get("file"),
            "size": result.get("size"),
            "verified": True
        }
        session["status"] = "provider_protected"

        result["session_id"] = session_id
        result["completed_at"] = completed_at

        return result

    except Exception as e:
        return {
            "ok": False,
            "error": str(e)
        }


@app.get("/api/protection/{vmid}/snapshots")
async def protection_snapshots(vmid: int):
    resource = next(
        (
            r for r in state.get("resources", [])
            if int(r.get("vmid", -1)) == vmid
            and r.get("type") == "lxc"
        ),
        None
    )

    if not resource:
        return {
            "ok": False,
            "error": "Managed LXC resource not found"
        }

    node = resource.get("node")

    if not node:
        return {
            "ok": False,
            "error": "Resource node unavailable"
        }

    try:
        snapshots = await pve_get(
            f"/nodes/{node}/lxc/{vmid}/snapshot"
        )

        return {
            "ok": True,
            "vmid": vmid,
            "node": node,
            "snapshots": snapshots
        }

    except Exception as e:
        return {
            "ok": False,
            "error": type(e).__name__
        }

async def pve_wait_task(node, upid, timeout_seconds=120):
    deadline = time.time() + timeout_seconds

    while time.time() < deadline:
        status = await pve_get(
            f"/nodes/{node}/tasks/{upid}/status"
        )

        if status.get("status") == "stopped":
            if status.get("exitstatus") != "OK":
                raise RuntimeError(
                    f"PVE task failed: "
                    f"{status.get('exitstatus', 'unknown')}"
                )
            return status

        await asyncio.sleep(1)

    raise RuntimeError("PVE task timeout")


@app.post("/api/protection/{vmid}/prepare")
async def protection_prepare(vmid: int, session_id: str):
    session = prepare_sessions.get(session_id)

    if not session:
        return {
            "ok": False,
            "error": "Invalid or expired prepare session"
        }

    try:
        _assert_app_operation(vmid, "update")
    except HostOperationDeniedError as exc:
        return _policy_denied_response(exc)

    provider_completed_at = session.get(
        "provider_completed_at"
    )

    if not provider_completed_at:
        return {
            "ok": False,
            "error": (
                "Provider protection must be completed "
                "before container protection"
            )
        }

    session_vmid = session.get("vmid")

    if session_vmid is not None and int(session_vmid) != vmid:
        return {
            "ok": False,
            "error": "Prepare session belongs to another resource"
        }

    resource = next(
        (
            r for r in state.get("resources", [])
            if int(r.get("vmid", -1)) == vmid
            and r.get("type") == "lxc"
        ),
        None
    )

    if not resource:
        return {
            "ok": False,
            "error": "Managed LXC resource not found"
        }

    node = resource.get("node")
    if not node:
        return {
            "ok": False,
            "error": "Resource node unavailable"
        }

    stamp = time.strftime(
        "%Y%m%d-%H%M%S",
        time.localtime()
    )
    snapname = f"cc-pre-update-{stamp}"

    snapshot_error = None

    try:
        upid = await pve_post(
            f"/nodes/{node}/lxc/{vmid}/snapshot",
            data={
                "snapname": snapname,
                "description": (
                    "URIester Control Center "
                    "pre-update protection"
                )
            }
        )

        await pve_wait_task(node, upid)

        snapshots = await pve_get(
            f"/nodes/{node}/lxc/{vmid}/snapshot"
        )

        created = next(
            (
                x for x in snapshots
                if x.get("name") == snapname
            ),
            None
        )

        if not created:
            raise RuntimeError(
                "Snapshot completed but verification failed"
            )

        result = {
            "ok": True,
            "vmid": vmid,
            "node": node,
            "method": "snapshot",
            "snapshot": snapname,
            "verified": True,
            "session_id": session_id
        }

        session["protection"] = result.copy()
        session["protection_completed_at"] = int(time.time())
        session["status"] = "ready"

        return result

    except Exception as e:
        snapshot_error = str(e)

    if "snapshot feature is not available" not in snapshot_error.lower():
        return {
            "ok": False,
            "vmid": vmid,
            "method": "snapshot",
            "error": snapshot_error
        }

    try:
        upid = await pve_post(
            f"/nodes/{node}/vzdump",
            data={
                "vmid": str(vmid),
                "storage": "local",
                "mode": "snapshot",
                "compress": "zstd",
                "notes-template": (
                    "URIester Control Center "
                    "pre-update protection"
                )
            }
        )

        await pve_wait_task(
            node,
            upid,
            timeout_seconds=900
        )

        backups = await pve_get(
            "/nodes/{}/storage/local/content".format(node)
        )

        candidates = [
            x for x in backups
            if x.get("content") == "backup"
            and int(x.get("vmid", -1)) == vmid
        ]

        if not candidates:
            raise RuntimeError(
                "Backup completed but verification failed"
            )

        latest = max(
            candidates,
            key=lambda x: x.get("ctime", 0)
        )

        backup_ctime = int(latest.get("ctime") or 0)

        if backup_ctime < provider_completed_at:
            raise RuntimeError(
                "Verified backup is older than provider protection"
            )

        result = {
            "ok": True,
            "vmid": vmid,
            "node": node,
            "method": "vzdump",
            "storage": "local",
            "volume": latest.get("volid"),
            "size": latest.get("size"),
            "ctime": backup_ctime,
            "snapshot_unavailable": True,
            "verified": True,
            "session_id": session_id
        }

        session["protection"] = result.copy()
        session["protection_completed_at"] = int(time.time())
        session["status"] = "ready"

        return result

    except Exception as e:
        return {
            "ok": False,
            "vmid": vmid,
            "method": "vzdump",
            "snapshot_error": snapshot_error,
            "error": str(e)
        }



@app.post("/api/update/preflight/{ct}/{name}")
async def generic_update_preflight(ct: int,name: str):
    from app.update_executor import run_verify

    item=find_app(ct,name)

    if not item:
        return {
            "ok":False,
            "error":"Application not found",
        }

    try:
        assessment=await catalog_assess(item)
        plan=build_plan(item,assessment)

        if plan.get("status")!="READY_FOR_PREFLIGHT":
            return {
                "ok":True,
                "supported":plan.get("supported",False),
                "assessment":assessment,
                "update_plan":plan,
                "preflight":{
                    "status":plan.get("status") or "NOT_REQUIRED",
                    "checks":[],
                },
            }

        host=next(
            (h for h in DOCKER_HOSTS if h["ct"]==ct),
            None,
        )

        preflight=run_verify(plan,host)

        return {
            "ok":True,
            "supported":True,
            "assessment":assessment,
            "update_plan":plan,
            "preflight":preflight,
        }

    except Exception as exc:
        return {
            "ok":False,
            "supported":True,
            "error":str(exc),
        }


@app.post("/api/update/prepare/{ct}/{name}")
async def generic_update_prepare(ct: int,name: str):
    from app.update_executor import run_verify
    from app.update_protection import run_protection

    item=find_app(ct,name)

    if not item:
        return {
            "ok":False,
            "error":"Application not found",
        }

    try:
        _assert_app_operation(ct, "update")
    except HostOperationDeniedError as exc:
        return _policy_denied_response(exc)

    try:
        assessment=await catalog_assess(item)
        plan=build_plan(item,assessment)

        if plan.get("status")!="READY_FOR_PREFLIGHT":
            return {
                "ok":False,
                "error":"Application is not ready for update preparation",
            }

        host=next(
            (
                h for h in DOCKER_HOSTS
                if int(h.get("ct",-1))==int(ct)
            ),
            None,
        )

        if not host:
            return {
                "ok":False,
                "error":"Application host not found",
            }

        preflight=await asyncio.to_thread(
            run_verify,
            plan,
            host,
        )

        if preflight.get("status")!="READY":
            return {
                "ok":False,
                "error":"Preflight is not READY",
                "preflight":preflight,
            }

        protection=await asyncio.to_thread(
            run_protection,
            plan,
            host,
        )

        if protection.get("status")!="READY":
            return {
                "ok":False,
                "error":protection.get("error") or "Protection failed",
                "preflight":preflight,
                "protection":protection,
            }

        return {
            "ok":True,
            "status":"READY",
            "assessment":assessment,
            "update_plan":plan,
            "preflight":preflight,
            "protection":protection,
        }

    except Exception as exc:
        return {
            "ok":False,
            "error":str(exc),
        }


@app.post("/api/update/prepare/{session_id}")
async def generic_prepare_update(session_id: str):
    from app.update_executor import run_verify
    from app.update_protection import run_protection
    from app.update_manifest import build_protection_manifest
    from app.update_sessions import (
        save_session,
        load_session,
        save_manifest,
        load_manifest,
    )

    session=load_session(session_id)

    if not session:
        return {
            "ok":False,
            "error":"Invalid or expired prepare session",
        }

    prepare_sessions[session_id]=session

    persisted_manifest=load_manifest(session_id)

    if session.get("status")=="ready":
        if not persisted_manifest:
            return {
                "ok":False,
                "error":"READY session has no protection manifest",
            }

        if (
            persisted_manifest.get("session_id")!=session_id
            or persisted_manifest.get("schema_version")!=2
            or persisted_manifest.get("verified") is not True
        ):
            return {
                "ok":False,
                "error":"READY session protection manifest is invalid",
            }

        return {
            "ok":True,
            "session_id":session_id,
            "status":"ready",
            "preflight":session.get("preflight"),
            "protection":session.get("protection"),
            "manifest":persisted_manifest,
            "session":session,
            "recovered":False,
            "idempotent":True,
        }

    if persisted_manifest:
        if (
            persisted_manifest.get("session_id")!=session_id
            or persisted_manifest.get("schema_version")!=2
            or persisted_manifest.get("verified") is not True
        ):
            return {
                "ok":False,
                "session_id":session_id,
                "error":"Existing protection manifest is invalid",
            }

        protection=session.get("protection") or {}

        if (
            protection.get("status")!="READY"
            or protection.get("verified") is not True
        ):
            return {
                "ok":False,
                "session_id":session_id,
                "error":"Protection manifest exists but session protection state is inconsistent",
            }

        expected_manifest=build_protection_manifest(session)

        comparable_expected=dict(expected_manifest)
        comparable_persisted=dict(persisted_manifest)

        comparable_expected.pop("created_at",None)
        comparable_persisted.pop("created_at",None)

        if comparable_expected!=comparable_persisted:
            return {
                "ok":False,
                "session_id":session_id,
                "error":"Existing protection manifest does not match session protection state",
            }

        session["manifest"]={
            "path":"/app/data/update-sessions/%s/protection-manifest.json" % session_id,
            "verified":True,
        }
        session["status"]="ready"
        session["prepared_at"]=int(time.time())
        session.pop("prepare_error",None)

        save_session(session)

        persisted_session=load_session(session_id)

        if (
            not persisted_session
            or persisted_session.get("status")!="ready"
        ):
            raise RuntimeError(
                "Recovered prepare session persistence verification failed."
            )

        prepare_sessions[session_id]=persisted_session

        return {
            "ok":True,
            "session_id":session_id,
            "status":"ready",
            "preflight":persisted_session.get("preflight"),
            "protection":persisted_session.get("protection"),
            "manifest":persisted_manifest,
            "session":persisted_session,
            "recovered":True,
            "idempotent":True,
        }

    if session.get("status") not in (
        "created",
        "prepare_failed",
    ):
        return {
            "ok":False,
            "error":"Prepare session is not in a preparable state",
        }

    ct=session.get("vmid")
    name=session.get("app")
    plan=session.get("plan")

    if ct is None or not name or not plan:
        return {
            "ok":False,
            "error":"Prepare session has no generic update plan",
        }

    try:
        _assert_app_operation(ct, "update")
    except HostOperationDeniedError as exc:
        return _policy_denied_response(exc)

    item=find_app(int(ct),name)

    if not item:
        return {
            "ok":False,
            "error":"Application not found",
        }

    host=next(
        (
            h for h in DOCKER_HOSTS
            if int(h.get("ct",-1))==int(ct)
        ),
        None,
    )

    if not host:
        return {
            "ok":False,
            "error":"Application host not found",
        }

    try:
        preflight=await asyncio.to_thread(
            run_verify,
            plan,
            host,
        )

        session["preflight"]=preflight

        if preflight.get("status")!="READY":
            session["status"]="prepare_failed"
            save_session(session)

            return {
                "ok":False,
                "error":"Preflight is not READY",
                "preflight":preflight,
            }

        session["status"]="protecting"
        save_session(session)

        protection=await asyncio.to_thread(
            run_protection,
            plan,
            host,
            session_id,
        )

        session["protection"]=protection

        if protection.get("status")!="READY":
            session["status"]="prepare_failed"
            save_session(session)

            return {
                "ok":False,
                "error":protection.get("error") or "Protection failed",
                "preflight":preflight,
                "protection":protection,
            }

        save_session(session)

        manifest=build_protection_manifest(session)

        manifest_path=save_manifest(
            session_id,
            manifest,
        )

        persisted_manifest=load_manifest(session_id)

        if persisted_manifest!=manifest:
            raise RuntimeError(
                "Persisted protection manifest verification failed."
            )

        if persisted_manifest.get("verified") is not True:
            raise RuntimeError(
                "Persisted protection manifest is not verified."
            )

        session["manifest"]={
            "path":manifest_path,
            "verified":True,
        }
        session["status"]="ready"
        session["prepared_at"]=int(time.time())
        session.pop("prepare_error",None)

        save_session(session)

        persisted_session=load_session(session_id)

        if not persisted_session:
            raise RuntimeError(
                "Prepared session persistence verification failed."
            )

        if persisted_session.get("status")!="ready":
            raise RuntimeError(
                "Persisted session is not READY."
            )

        prepare_sessions[session_id]=persisted_session

        return {
            "ok":True,
            "session_id":session_id,
            "status":"ready",
            "preflight":preflight,
            "protection":protection,
            "manifest":persisted_manifest,
            "session":persisted_session,
            "recovered":False,
            "idempotent":False,
        }

    except Exception as exc:
        session["status"]="prepare_failed"
        session["prepare_error"]=str(exc)

        try:
            save_session(session)
        except Exception:
            pass

        return {
            "ok":False,
            "session_id":session_id,
            "error":str(exc),
            "session":session,
        }


@app.post("/api/update/execute/{session_id}")
async def generic_execute_update(session_id: str):
    from app.update_execution import execute_update_journaled
    from app.update_sessions import (
        load_session,
        load_update_state,
    )

    session=load_session(session_id)

    if not session:
        return {
            "ok":False,
            "error":"Update session does not exist",
        }

    if session.get("status")!="ready":
        return {
            "ok":False,
            "session_id":session_id,
            "error":"Update session is not ready",
            "status":session.get("status"),
        }

    if load_update_state(session_id):
        return {
            "ok":False,
            "session_id":session_id,
            "error":"Update execution state already exists",
        }

    try:
        _assert_app_operation(session.get("vmid"), "update")
    except HostOperationDeniedError as exc:
        return _policy_denied_response(exc)

    try:
        result=await asyncio.to_thread(
            execute_update_journaled,
            session_id,
            DOCKER_HOSTS,
            True,
        )

        host=next(
            (
                h for h in DOCKER_HOSTS
                if h["ct"]==session.get("vmid")
            ),
            None,
        )

        if host:
            await refresh_host(host)
            state["apps"].sort(
                key=lambda x: (
                    x["ct"],
                    x["name"].lower(),
                )
            )
            state["last_refresh"]=int(time.time())

        return {
            "ok":True,
            "session_id":session_id,
            "status":result.get("status"),
            "execution":result,
        }

    except Exception as exc:
        persisted=load_session(session_id)

        return {
            "ok":False,
            "session_id":session_id,
            "status":(
                persisted.get("status")
                if persisted
                else "unknown"
            ),
            "error":str(exc),
        }

@app.get("/api/update/progress/{session_id}")
async def generic_update_progress(session_id: str):
    from app.update_sessions import (
        load_session,
        load_update_state,
    )

    session=load_session(session_id)
    if not session:
        return {
            "ok":False,
            "error":"Update session does not exist",
        }

    update_state=load_update_state(session_id)

    return {
        "ok":True,
        "session_id":session_id,
        "session_status":session.get("status"),
        "execution":update_state,
    }

def _pve_network_discovery():
    network = network_status(probe=False)
    if not network.get("configured"):
        raise RuntimeError("Proxmox network SSH no està configurat")

    proxmox_config = site_config_store.SITE_CONFIG.provider_config("proxmox")
    network_ssh = proxmox_config.get("network_ssh") or {}

    script = r'''python3 - <<'PYREMOTE'
import json
import os
import re
import subprocess
import socket

def run(cmd):
    try:
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=5
        ).stdout.strip()
    except Exception:
        return ""

def read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except Exception:
        return ""

def cmdline(*args):
    return run(list(args))

interfaces = []

for name in sorted(os.listdir("/sys/class/net")):
    base = f"/sys/class/net/{name}"
    device_link = os.path.realpath(f"{base}/device")

    if "/pci" not in device_link:
        continue

    address = read(f"{base}/address")
    operstate = read(f"{base}/operstate")
    flags_raw = read(f"{base}/flags")
    try:
        admin_up = bool(int(flags_raw, 16) & 0x1)
    except (TypeError, ValueError):
        admin_up = False
    carrier = read(f"{base}/carrier")
    rx_bytes = int(read(f"{base}/statistics/rx_bytes") or 0)
    tx_bytes = int(read(f"{base}/statistics/tx_bytes") or 0)
    rx_packets = int(read(f"{base}/statistics/rx_packets") or 0)
    tx_packets = int(read(f"{base}/statistics/tx_packets") or 0)
    rx_errors = int(read(f"{base}/statistics/rx_errors") or 0)
    tx_errors = int(read(f"{base}/statistics/tx_errors") or 0)
    rx_dropped = int(read(f"{base}/statistics/rx_dropped") or 0)
    tx_dropped = int(read(f"{base}/statistics/tx_dropped") or 0)

    info = cmdline("ethtool", "-i", name)
    driver = ""
    bus = ""

    for line in info.splitlines():
        if line.startswith("driver:"):
            driver = line.split(":",1)[1].strip()
        elif line.startswith("bus-info:"):
            bus = line.split(":",1)[1].strip()

    pci = ""
    if bus:
        pci = cmdline("lspci", "-s", bus)
        pci = re.sub(r"^[^ ]+\s+", "", pci)

    ip_output = cmdline("ip", "-j", "addr", "show", "dev", name)
    addresses = []

    try:
        data = json.loads(ip_output)
        for a in data[0].get("addr_info", []):
            addresses.append({
                "family": a.get("family"),
                "address": a.get("local"),
                "prefix": a.get("prefixlen")
            })
    except Exception:
        pass

    item = {
        "name": name,
        "mac": address,
        "state": operstate,
        "admin_up": admin_up,
        "carrier": carrier == "1",
        "driver": driver,
        "bus": bus,
        "hardware": pci,
        "addresses": addresses,
        "statistics": {
            "rx_bytes": rx_bytes,
            "tx_bytes": tx_bytes,
            "rx_packets": rx_packets,
            "tx_packets": tx_packets,
            "rx_errors": rx_errors,
            "tx_errors": tx_errors,
            "rx_dropped": rx_dropped,
            "tx_dropped": tx_dropped
        },
        "type": "wifi" if os.path.exists(f"{base}/wireless") else "ethernet"
    }

    if item["type"] == "ethernet":
        settings = cmdline("ethtool", name)
        speed = None
        duplex = None
        autoneg = None
        link = None

        for line in settings.splitlines():
            line = line.strip()
            if line.startswith("Speed:"):
                speed = line.split(":",1)[1].strip()
            elif line.startswith("Duplex:"):
                duplex = line.split(":",1)[1].strip()
            elif line.startswith("Auto-negotiation:"):
                autoneg = line.split(":",1)[1].strip()
            elif line.startswith("Link detected:"):
                link = line.split(":",1)[1].strip() == "yes"

        item["ethernet"] = {
            "speed": speed,
            "duplex": duplex,
            "autonegotiation": autoneg,
            "link": link
        }

    else:
        iw = cmdline("iw", "dev", name, "link")
        wifi = {
            "connected": False,
            "ssid": None,
            "bssid": None,
            "frequency_mhz": None,
            "signal_dbm": None,
            "rx_bitrate": None,
            "tx_bitrate": None
        }

        if iw.startswith("Connected to "):
            wifi["connected"] = True

        for line in iw.splitlines():
            s = line.strip()
            if s.startswith("Connected to "):
                wifi["bssid"] = s.split()[2]
            elif s.startswith("SSID:"):
                wifi["ssid"] = s.split(":",1)[1].strip()
            elif s.startswith("freq:"):
                try:
                    wifi["frequency_mhz"] = float(s.split(":",1)[1].strip())
                except Exception:
                    pass
            elif s.startswith("signal:"):
                try:
                    wifi["signal_dbm"] = float(s.split()[1])
                except Exception:
                    pass
            elif s.startswith("rx bitrate:"):
                wifi["rx_bitrate"] = s.split(":",1)[1].strip()
            elif s.startswith("tx bitrate:"):
                wifi["tx_bitrate"] = s.split(":",1)[1].strip()

        item["wifi"] = wifi

    interfaces.append(item)

bridges = {}
for name in sorted(os.listdir("/sys/class/net")):
    bridge_dir = f"/sys/class/net/{name}/brif"
    if not os.path.isdir(bridge_dir):
        continue
    bridges[name] = sorted(os.listdir(bridge_dir))

routes = cmdline("ip", "-j", "route", "show", "default")
default_routes = []
try:
    default_routes = json.loads(routes)
except Exception:
    pass

print(json.dumps({
    "node": socket.gethostname().split(".")[0],
    "interfaces": interfaces,
    "bridges": bridges,
    "default_routes": default_routes
}))
PYREMOTE'''

    if network_ssh.get("host_key_records"):
        return json.loads(ssh_run(ssh_settings.network_host(network_ssh), script, timeout=15))
    cmd = [
        "ssh",
        "-i", network_ssh.get("ssh_key_path", SSH_KEY),
        "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=3",
        "-o", "StrictHostKeyChecking=yes",
        f"{network_ssh.get('user','root')}@{network_ssh.get('host')}",
        script
    ]

    r = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=15
    )

    if r.returncode != 0:
        raise RuntimeError(
            r.stderr.strip() or "PVE network discovery failed"
        )

    return json.loads(r.stdout)


@app.get("/api/network")
async def get_network():
    network = network_status(probe=False)
    if not network.get("configured"):
        return unavailable_response(
            "network",
            network,
            "La gestió de xarxa per SSH no està configurada.",
            node=None,
            interfaces=[],
            bridges={},
            default_routes=[],
        )

    try:
        data = await asyncio.to_thread(_pve_network_discovery)
        return {
            "ok": True,
            "status": "available",
            "available": True,
            "node": None,
            **data
        }
    except Exception as exc:
        return {
            "ok": False,
            "status": "unavailable",
            "available": False,
            "node": None,
            "error": str(exc),
            "interfaces": [],
            "bridges": {},
            "default_routes": []
        }

def _pve_network_command(command, timeout=20):
    network = network_status(probe=False)
    if not network.get("configured"):
        raise RuntimeError("Proxmox network SSH no està configurat")

    proxmox_config = site_config_store.SITE_CONFIG.provider_config("proxmox")
    network_ssh = proxmox_config.get("network_ssh") or {}

    if network_ssh.get("host_key_records"):
        return ssh_run(ssh_settings.network_host(network_ssh), command, timeout=timeout)
    cmd = [
        "ssh",
        "-i", network_ssh.get("ssh_key_path", SSH_KEY),
        "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=3",
        "-o", "StrictHostKeyChecking=yes",
        f"{network_ssh.get('user','root')}@{network_ssh.get('host')}",
        command
    ]
    r = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout
    )
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or "PVE network command failed")
    return r.stdout.strip()


@app.post("/api/network/{interface}/up")
async def network_up(interface: str):
    try:
        data = await asyncio.to_thread(_pve_network_discovery)
        valid = {x["name"] for x in data["interfaces"]}
        if interface not in valid:
            return {"ok": False, "error": "Interfície no vàlida"}

        await asyncio.to_thread(
            _pve_network_command,
            f"ip link set dev {interface} up"
        )
        return {"ok": True}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@app.post("/api/network/{interface}/down")
async def network_down(interface: str):
    if interface == "nic2":
        return {
            "ok": False,
            "error": "nic2 és la interfície de gestió del PVE i no es pot baixar des del Control Center"
        }

    try:
        data = await asyncio.to_thread(_pve_network_discovery)
        valid = {x["name"] for x in data["interfaces"]}
        if interface not in valid:
            return {"ok": False, "error": "Interfície no vàlida"}

        await asyncio.to_thread(
            _pve_network_command,
            f"ip link set dev {interface} down"
        )
        return {"ok": True}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@app.post("/api/network/{interface}/reconnect")
async def network_reconnect(interface: str):
    if interface != "wlp12s0":
        return {"ok": False, "error": "Reconnect només és aplicable al Wi-Fi"}

    try:
        await asyncio.to_thread(
            _pve_network_command,
            "wpa_cli -i wlp12s0 reconnect"
        )
        return {"ok": True}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

# ---------------------------------------------------------------------------
# Network live speed test
# ---------------------------------------------------------------------------

_network_speedtests = {}
_network_speedtests_lock = threading.Lock()
_network_speedtest_history_file = "/app/data/network-speedtests.json"


def _network_save_last_speedtest(test):
    import json
    import os
    import tempfile

    interface = test.get("interface")
    if not interface:
        return

    data = {}

    try:
        with open(_network_speedtest_history_file, "r") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        data = {}

    data[interface] = {
        "interface": interface,
        "finished_at": test.get("finished_at"),
        "ping_ms": test.get("ping_ms"),
        "jitter_ms": test.get("jitter_ms"),
        "download_mbps": test.get("download_mbps"),
        "upload_mbps": test.get("upload_mbps"),
        "packet_loss": test.get("packet_loss"),
        "server": test.get("server"),
        "isp": test.get("isp"),
        "result_url": test.get("result_url")
    }

    directory = os.path.dirname(_network_speedtest_history_file)
    os.makedirs(directory, exist_ok=True)

    fd, tmp = tempfile.mkstemp(
        prefix="network-speedtests-",
        suffix=".json",
        dir=directory
    )

    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, _network_speedtest_history_file)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _network_load_last_speedtests():
    import json

    try:
        with open(_network_speedtest_history_file, "r") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _network_speedtest_worker(test_id, interface):
    import re
    import time

    proxmox_config = site_config_store.SITE_CONFIG.provider_config("proxmox")
    network_ssh = proxmox_config.get("network_ssh") or {}

    remote_cmd = (
        "timeout -k 5s 120s script -e -q -c "
        f"'speedtest -I {interface} --accept-license --accept-gdpr' "
        "/dev/null"
    )

    ssh_cmd = [
        "ssh",
        "-tt",
        "-i", network_ssh.get("ssh_key_path", SSH_KEY),
        "-o", "BatchMode=yes",
        "-o", "ConnectTimeout=3",
        "-o", "StrictHostKeyChecking=yes",
        f"{network_ssh.get('user','root')}@{network_ssh.get('host')}",
        remote_cmd
    ]

    ssh_context = None
    last_error = None
    try:
        if network_ssh.get("host_key_records"):
            ssh_context = shared_ssh_command(ssh_settings.network_host(network_ssh), remote_cmd)
            shared_cmd = ssh_context.__enter__()
            process = subprocess.Popen([shared_cmd[0], "-tt", *shared_cmd[1:]], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=0)
        else:
            process = subprocess.Popen(
                ssh_cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                bufsize=0
            )

        with _network_speedtests_lock:
            _network_speedtests[test_id]["status"] = "running"

        buffer = ""

        while True:
            chunk = process.stdout.read(1)

            if not chunk:
                break

            char = chunk.decode("utf-8", errors="replace")

            if char not in ("\r", "\n"):
                buffer += char
                continue

            line = buffer.strip()
            buffer = ""

            if not line:
                continue

            if re.search(r"error|failed|unable|timed out|unreachable|no route", line, re.I):
                last_error = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", line)[:500]

            update = {}

            m = re.search(
                r"Server:\s*(.+?)\s+\(id:\s*(\d+)\)",
                line
            )
            if m:
                update["server"] = m.group(1).strip()
                update["server_id"] = m.group(2)

            m = re.search(r"ISP:\s*(.+)", line)
            if m:
                update["isp"] = m.group(1).strip()

            m = re.search(
                r"Idle Latency:\s*([\d.]+)\s*ms.*?"
                r"jitter:\s*([\d.]+)ms",
                line
            )
            if m:
                update["ping_ms"] = float(m.group(1))
                update["jitter_ms"] = float(m.group(2))
                update["phase"] = "download"

            m = re.search(
                r"Download:\s*([\d.]+)\s*Mbps.*?\]\s*(\d+)%",
                line
            )
            if m:
                update["phase"] = "download"
                update["current_mbps"] = float(m.group(1))
                update["progress"] = int(m.group(2))

            m = re.search(
                r"Download:\s*([\d.]+)\s*Mbps\s*"
                r"\(data used:\s*([\d.]+)\s*MB\)",
                line
            )
            if m:
                update["download_mbps"] = float(m.group(1))
                update["download_data_mb"] = float(m.group(2))
                update["current_mbps"] = float(m.group(1))
                update["progress"] = 100
                update["phase"] = "upload"

            m = re.search(
                r"Upload:\s*([\d.]+)\s*Mbps.*?\]\s*(\d+)%",
                line
            )
            if m:
                update["phase"] = "upload"
                update["current_mbps"] = float(m.group(1))
                update["progress"] = int(m.group(2))

            m = re.search(
                r"Upload:\s*([\d.]+)\s*Mbps\s*"
                r"\(data used:\s*([\d.]+)\s*MB\)",
                line
            )
            if m:
                update["upload_mbps"] = float(m.group(1))
                update["upload_data_mb"] = float(m.group(2))
                update["current_mbps"] = float(m.group(1))
                update["progress"] = 100
                update["phase"] = "finishing"

            m = re.search(r"Packet Loss:\s*([\d.]+)%", line)
            if m:
                update["packet_loss"] = float(m.group(1))

            m = re.search(r"Result URL:\s*(https?://\S+)", line)
            if m:
                update["result_url"] = m.group(1)

            if update:
                update["updated_at"] = time.time()
                with _network_speedtests_lock:
                    _network_speedtests[test_id].update(update)

        rc = process.wait()

        with _network_speedtests_lock:
            test = _network_speedtests[test_id]

            success = rc == 0 and test.get("download_mbps") is not None and test.get("upload_mbps") is not None
            if success:
                test["status"] = "complete"
                test["phase"] = "complete"
                test["progress"] = 100
                test["current_mbps"] = None
            else:
                test["status"] = "error"
                test["phase"] = "error"
                test["error"] = last_error or ("Temps d’espera esgotat: comprova la connectivitat de la interfície" if rc in (124, 137) else f"Speedtest sense mesures vàlides (codi {rc})")

            test["finished_at"] = time.time()
            completed_test = dict(test) if success else None

        if completed_test:
            _network_save_last_speedtest(completed_test)

    except Exception as exc:
        with _network_speedtests_lock:
            test = _network_speedtests.get(test_id)
            if test:
                test["status"] = "error"
                test["phase"] = "error"
                test["error"] = str(exc)
                test["finished_at"] = time.time()

    finally:
        if ssh_context is not None:
            ssh_context.__exit__(None, None, None)


@app.post("/api/network/{interface}/speedtest/start")
async def network_speedtest_start(interface: str):
    import time
    import uuid

    try:
        data = await asyncio.to_thread(_pve_network_discovery)
        valid = {x["name"] for x in data["interfaces"]}

        if interface not in valid:
            return {"ok": False, "error": "Interfície no vàlida"}

        iface = next(
            x for x in data["interfaces"]
            if x["name"] == interface
        )

        if not iface.get("carrier"):
            return {
                "ok": False,
                "error": "La interfície no té link actiu"
            }

        with _network_speedtests_lock:
            for test in _network_speedtests.values():
                if (
                    test["interface"] == interface
                    and test["status"] in ("starting", "running")
                ):
                    return {
                        "ok": False,
                        "error": "Ja hi ha un speed test en curs"
                    }

            test_id = uuid.uuid4().hex

            _network_speedtests[test_id] = {
                "id": test_id,
                "interface": interface,
                "status": "starting",
                "phase": "connecting",
                "progress": 0,
                "current_mbps": None,
                "ping_ms": None,
                "jitter_ms": None,
                "download_mbps": None,
                "upload_mbps": None,
                "download_data_mb": None,
                "upload_data_mb": None,
                "packet_loss": None,
                "server": None,
                "server_id": None,
                "isp": None,
                "result_url": None,
                "error": None,
                "started_at": time.time(),
                "updated_at": time.time(),
                "finished_at": None
            }

        # El speedtest necessita una interfície L3.
        # Si l'adaptador físic pertany a un bridge, fem el test
        # sobre el bridge que conté la IP, mantenint el nom físic
        # com a identitat visible del test.
        test_interface = interface

        for bridge_name, members in data.get("bridges", {}).items():
            if interface in members:
                test_interface = bridge_name
                break

        _network_speedtests[test_id]["test_interface"] = test_interface

        thread = threading.Thread(
            target=_network_speedtest_worker,
            args=(test_id, test_interface),
            daemon=True
        )
        thread.start()

        return {
            "ok": True,
            "test_id": test_id
        }

    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@app.get("/api/network/speedtest/last/{interface}")
async def network_speedtest_last(interface: str):
    data = await asyncio.to_thread(_network_load_last_speedtests)
    return {
        "ok": True,
        "test": data.get(interface)
    }


@app.get("/api/network/speedtest/{test_id}")
async def network_speedtest_status(test_id: str):
    with _network_speedtests_lock:
        test = _network_speedtests.get(test_id)

        if not test:
            return {
                "ok": False,
                "error": "Speed test desconegut"
            }

        return {
            "ok": True,
            **test
        }

@app.get("/api/backups")
async def get_backups():
    from app.backups import discover
    from app.external_backups import discover_external
    config = site_config_store.SITE_CONFIG.provider_config("truenas")
    async def remote(command):
        if config.get("credential_ref") and config.get("host_key_records"):
            return await asyncio.to_thread(ssh_run, ssh_settings.network_host(config), command, timeout=45)
        proc = await asyncio.to_thread(subprocess.run, [
            "ssh", "-i", config.get("ssh_key_path", SSH_KEY),
            "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
            "-o", "StrictHostKeyChecking=yes",
            f"{config.get('ssh_user','truenas_admin')}@{config.get('host')}", command
        ], capture_output=True, text=True, timeout=45, check=True)
        return proc.stdout
    result, external = await asyncio.gather(discover(pve_get), discover_external(remote, bool(config)))
    result["external"] = external
    return result
