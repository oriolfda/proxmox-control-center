"""Shared SSH identity inventory and verified connection setup."""
import re
import uuid
from urllib.parse import urlsplit
from app.proxmox_provider import public_proxmox_status
from pathlib import Path
from app import site_config as site
from app.credential_store import credential_root, load_credential_secret, set_credential
from app.managed_host_runtime import generate_ssh_keypair
from app.remote import run

def inventory():
    identities = []
    for path in Path(credential_root()).glob("*/*/metadata.json"):
        ref = "credential:" + "/".join(path.parts[-3:-1])
        try:
            secret = load_credential_secret(ref)
            if secret.get("private_key") and ref.startswith("credential:ssh/"):
                identities.append({"ref": ref, "public_key": secret.get("public_key", "")})
        except (ValueError, RuntimeError, OSError):
            continue
    connections = []
    for host in site.SITE_CONFIG.hosts:
        endpoint = host.endpoints.get("ssh") or {}
        if host.credential_refs.get("ssh"):
            connections.append({"host": host.primary_address, "user": endpoint.get("user"), "ref": host.credential_refs["ssh"], "module": "Apps"})
    network = site.SITE_CONFIG.provider_config("proxmox").get("network_ssh") or {}
    if network.get("host"):
        connections.append({"host": network["host"], "user": network.get("user"), "ref": network.get("credential_ref"), "module": "Xarxa"})
    return {"identities": identities, "connections": connections, "proxmox_host": urlsplit(public_proxmox_status(site.SITE_CONFIG).get("url") or "").hostname or ""}

def generate():
    private, public = generate_ssh_keypair()
    ref = "credential:ssh/" + uuid.uuid4().hex
    set_credential(ref, {"private_key": private, "public_key": public}, kind="ssh")
    return {"ref": ref, "public_key": public}

def configure(data):
    host, user, ref = (str(data.get(k, "")).strip() for k in ("host", "user", "ref"))
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.:-]*", host) or not re.fullmatch(r"[a-z_][a-z0-9_-]*", user):
        raise ValueError("Host o usuari no vàlid")
    if not load_credential_secret(ref).get("private_key"):
        raise ValueError("Identitat no vàlida")
    records = str(data.get("host_key_records", "")).strip()
    if not records or "\n" in records or not records.startswith(host + " "):
        raise ValueError("Cal la clau pública del servidor, verificada independentment")
    endpoint = {"user": user, "host_key_records": records}
    run({"ip": host, "endpoints": {"ssh": endpoint}, "credential_refs": {"ssh": ref}}, "test -d /sys/class/net && command -v ip && command -v pveversion", timeout=15)
    config = site.SITE_CONFIG.provider_config("proxmox")
    updated = site.SITE_CONFIG.with_provider_config("proxmox", {**config, "network_ssh": {"host": host, "user": user, "credential_ref": ref, "host_key_records": records}})
    path = site.save_site_config(updated)
    site.activate_site_config(updated, path=path)
    return {"ok": True}

def network_host(config):
    return {"ip": config["host"], "endpoints": {"ssh": {"user": config["user"], "host_key_records": config.get("host_key_records", "")}}, "credential_refs": {"ssh": config["credential_ref"]}}
